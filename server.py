"""Local SciBenchmark development service."""
import os
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[var] = '1'

from contextlib import closing
import threading
from jobs import Queue, Busy
import argparse
import json
import secrets
import sqlite3
import statistics
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from problems import PROBLEMS, cases, source

ROOT = Path(__file__).resolve().parent
MODE = 'examples'
DB = ROOT/'scores.sqlite3'
TOKEN = secrets.token_urlsafe()
PORT = 8742


def score(records, suite):
    if isinstance(records, dict):
        raise ValueError(str(records.get('error','Invalid output'))[:220])
    if not isinstance(records,list) or len(records)!=5*len(suite):
        raise ValueError('Incomplete run')
    times, errors = [], []
    for i,(ns,values) in enumerate(records):
        ref = suite[i//5][1]
        arr = np.asarray(values,dtype=float)
        if arr.shape!=ref.shape or not np.isfinite(arr).all():
            raise ValueError(f'Expected {ref.size} finite values')
        if type(ns) is not int or not 0 < ns < 10**10:
            raise ValueError('Invalid timing')
        times.append(ns/1e6)
        errors.append(float(np.linalg.norm(arr-ref)/np.linalg.norm(ref)))
    if not np.isfinite(max(errors)) or max(errors)>0.05:
        raise ValueError('Worst relative L2 error exceeds 5%. Check the problem definition.')
    return statistics.median(times),max(errors)


def benchmark(key,code,mode,seed=418,*,calibrate=False):
    suite = list(cases(key,seed))
    payload = json.dumps(dict(code=code,inputs=[args for args,_ in suite]), default=lambda a:a.tolist())
    if mode=='modal':
        if key!='poisson':
            raise ValueError('Practice is limited to Poisson')
        from modal_runner import run
        reference = None
        if calibrate:
            problem = PROBLEMS[key]
            ref_code = source(problem,problem['methods']['Spectral inversion'])
            reference = json.dumps({**json.loads(payload),'code':ref_code})
        records, baseline = run(payload,reference)
        if calibrate:
            try:
                ref_ms,ref_error = score(baseline,suite)
                if ref_error>1e-10:
                    raise ValueError('Inaccurate reference')
            except (ValueError,TypeError,OverflowError) as exc:
                raise ValueError('Spectral reference failed validation.') from exc
        if isinstance(records,dict):
            raise ValueError('Solver failed. Check solve(f) and return a flat array.')
        try:
            ms,error = score(records,suite)
            return (ms,error,ref_ms) if calibrate else (ms,error)
        except (TypeError,OverflowError,ValueError) as exc:
            raise ValueError('Invalid output. Return 1,024 finite numbers within 5% error.') from exc
    if mode=='docker':
        name = 'sci-'+secrets.token_hex(8)
        cmd = ['docker','run','--rm','-i','--name',name,'--network=none','--read-only',
               '--cap-drop=ALL','--security-opt=no-new-privileges','--memory=512m',
               '--cpus=1','--pids-limit=32','-e','OPENBLAS_NUM_THREADS=1','scibench:v1']
    elif mode=='trusted':
        cmd = [sys.executable,'-I','-B',str(ROOT/'runner.py')]
    else:
        raise ValueError('Custom code disabled. See README for runner options.')
    try:
        result = subprocess.run(cmd,input=payload,text=True,capture_output=True,timeout=10)
    except subprocess.TimeoutExpired:
        if mode=='docker':
            subprocess.run(['docker','rm','-f',name],capture_output=True,timeout=5)
        raise ValueError('Run exceeded 10 seconds')
    if result.returncode:
        raise ValueError('Runner failed. Check the environment and resource limits.')
    return score(json.loads(result.stdout),suite)


def evaluate(key,code,mode):
    # Keep practice metrics comparable. Fresh cases are a correctness gate only.
    metrics = benchmark(key,code,mode,calibrate=True) if mode=='modal' else benchmark(key,code,mode)
    try:
        benchmark(key,code,mode,seed=secrets.randbits(128))
    except ValueError as exc:
        raise ValueError('Fresh-case validation failed. Check your solver on new inputs.') from exc
    return metrics


def save(key,author,method,code):
    ms,error = benchmark(key,code,MODE)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,CURRENT_TIMESTAMP)',
                   (MODE,key,author,method,code,ms,error))
    return dict(ms=ms,error=error)


def setup():
    global queue
    queue = Queue(DB,MODE)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS runs
            (mode, problem, author, method, code, ms REAL, error REAL, created)''')
        if MODE=='modal':
            return  # Never start paid jobs or send code during setup.
        for key,p in PROBLEMS.items():
            for name,body in p['methods'].items():
                code = source(p,body)
                if not db.execute("SELECT 1 FROM runs WHERE mode=? AND problem=? AND author='SciBenchmark' AND code=?",
                                  (MODE,key,code)).fetchone():
                    save(key,'SciBenchmark',name,code)


def catalog():
    if MODE=='modal':
        # Display the original static references, never rank private practice against them.
        payload = (ROOT/'index.html').read_text().split('const snapshot=')[1].splitlines()[0]
        return dict(mode=MODE,token=TOKEN,problems={'poisson':json.loads(payload)['problems']['poisson']})
    with closing(sqlite3.connect(DB)) as db, db:
        db.row_factory = sqlite3.Row
        return dict(mode=MODE,token=TOKEN,problems={
            key:dict(title=p['title'],area=p['area'],equation=p['equation'],description=p['description'],
                     starter=source(p,next(iter(p['methods'].values()))),
                     runs=[dict(row) for row in db.execute(
                         'SELECT author,method,ms,error,code,created FROM runs WHERE mode=? AND problem=? ORDER BY ms,error',
                         (MODE,key))]) for key,p in PROBLEMS.items()})


def submit(data):
    if not isinstance(data,dict):
        raise ValueError('Expected an object')
    for field,limit in [('key',12),('author',30),('method',60),('code',16000)]:
        val = data.get(field)
        if not isinstance(val,str) or not val.strip() or len(val)>limit:
            raise ValueError('Invalid '+field)
    if data['key'] not in PROBLEMS or data['author'].strip().lower()=='scibenchmark':
        raise ValueError('Unknown challenge or reserved display name')
    if MODE=='modal' and data['key']!='poisson':
        raise ValueError('Practice is limited to Poisson')
    return queue.enqueue(data['key'],data['author'].strip(),data['method'].strip(),data['code'])


class Handler(BaseHTTPRequestHandler):
    # Browsers may preconnect without sending a request. Release idle sockets.
    timeout = 15

    def respond(self,data,status=200,mime='application/json'):
        body = data if isinstance(data,bytes) else json.dumps(data,allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host')!=f'127.0.0.1:{PORT}':
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path=='/api/jobs' or path.startswith('/api/jobs/'):
            if self.headers.get('X-Run-Token')!=TOKEN:
                return self.send_error(403)
            result = queue.read(None if path=='/api/jobs' else path.split('/')[-1])
            if result is None:
                return self.respond(dict(message='Unknown job'),404)
            return self.respond(result)
        if path=='/api/catalog':
            return self.respond(catalog())
        if path in ('/','/index.html'):
            return self.respond((ROOT/'index.html').read_bytes(),mime='text/html')
        self.send_error(404)

    def do_POST(self):
        host = f'127.0.0.1:{PORT}'
        if (self.path!='/api/jobs' or self.headers.get('Host')!=host or
            self.headers.get('Origin')!='http://'+host or self.headers.get('X-Run-Token')!=TOKEN):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0<size<=65536:
                raise ValueError('Request must fit in 64 KB')
            self.respond(submit(json.loads(self.rfile.read(size))),202)
        except Busy as exc:
            self.respond(dict(message=str(exc)),429)
        except (ValueError,TypeError,KeyError,OverflowError,OSError,subprocess.SubprocessError) as exc:
            self.respond(dict(message=str(exc)[:240]),400)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runner',choices=['docker','trusted','modal'],default='docker')
    args = parser.parse_args()
    MODE = args.runner
    if MODE=='modal':
        import modal
        if modal.__version__!='1.7.1':
            parser.error('Install requirements-modal.txt in a separate virtual environment.')
        print('Opt-in Modal practice. Each submission sends code to Modal and may incur charges.')
    if MODE=='trusted':
        print('WARNING: pasted Python runs with your full user permissions. Only run your own code.')
    service = ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    setup()
    queue.recover()
    threading.Thread(target=queue.work,args=(evaluate,),daemon=True).start()
    print(f'Open http://127.0.0.1:{PORT}')
    service.serve_forever()
