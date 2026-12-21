"""Configure the community API and run the outbound Poisson pilot coordinator."""
from getpass import getpass
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT.parent/'work'
STATE = Path.home()/'.scibenchmark'
DATABASE = 'scibenchmark-community'
WORKER = 'scibenchmark-api'
CONFIG = dict(name=WORKER,main='api.mjs',compatibility_date='2026-12-01',
              workers_dev=False,preview_urls=False,
              routes=[dict(pattern='scibenchmark.io/api/*',zone_name='scibenchmark.io')])
NODE = TOOLS/'jsdeps/nodejs_wheel/bin/node'
CLI = TOOLS/'cfcli/node_modules/wrangler/bin/wrangler.js'


def wr(*args,read=False):
    command = [str(NODE),str(CLI)] if NODE.exists() and CLI.exists() else [shutil.which('wrangler') or 'wrangler']
    result = subprocess.run([*command,*args],check=True,text=True,capture_output=False,
                            stdout=subprocess.PIPE if read else None)
    if read:
        return json.loads(result.stdout)


def deploy(dry=False):
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        shutil.copy(ROOT/'api.mjs','api.mjs')
        shutil.copy(ROOT/'schema.sql','schema.sql')
        config = Path('wrangler.json')
        config.write_text(json.dumps(CONFIG))
        if dry:
            uid='11111111-1111-4111-8111-111111111111'
        else:
            try:
                authenticated=wr('whoami','--json',read=True).get('loggedIn')
            except subprocess.CalledProcessError:
                authenticated=False
            if not authenticated:
                wr('login','--scopes','account:read','user:read','zone:read','workers:write','workers_routes:write','d1:write')
            def lookup():
                return next((d['uuid'] for d in wr('d1','list','--json',read=True) if d['name']==DATABASE),None)
            uid=lookup()
            if not uid:
                wr('d1','create',DATABASE,'--no-update-config')
                uid=lookup()
            if not uid:
                raise SystemExit('Database not found. Check the selected Cloudflare account.')
        config.write_text(json.dumps({**CONFIG,'d1_databases':[dict(binding='DB',database_name=DATABASE,database_id=uid)],
                                      'vars':{'SUBMISSIONS':'on'}}))
        if dry:
            wr('deploy','--dry-run')
        else:
            wr('d1','execute',DATABASE,'--remote','--file=schema.sql','--yes')
            oauth=os.getenv('SCIBENCH_GITHUB_ID','Ov23liM9cP7NNhJVVTxa')
            secret=getpass('GitHub OAuth app client secret (hidden): ').strip()
            if not oauth or len(secret)<20:
                raise SystemExit('Missing OAuth credentials.')
            key=secrets.token_urlsafe(48)
            bundle=Path('bindings.json')
            bundle.write_text(json.dumps(dict(GITHUB_ID=oauth,GITHUB_SECRET=secret,RUNNER_KEY=key)))
            wr('deploy','--secrets-file',str(bundle))
            (STATE/'coordinator.key').write_text(key)
        os.chdir(ROOT)


def main():
    os.umask(0o077)
    os.chdir(ROOT)
    os.environ['WRANGLER_SEND_METRICS']='false'
    os.environ['WRANGLER_HIDE_BANNER']='true'
    if NODE.exists():
        os.environ['PATH']=str(NODE.parent)+os.pathsep+os.environ['PATH']
    if '--dry-run' in sys.argv:
        deploy(True)
        return
    STATE.mkdir(mode=0o700,exist_ok=True)
    keyfile=STATE/'coordinator.key'
    if not keyfile.exists() or '--deploy' in sys.argv:
        deploy()
    os.environ['SCIBENCH_RUNNER_KEY']=keyfile.read_text().strip()
    python=TOOLS/'pilotenv/bin/python3'
    if python.exists() and (TOOLS/'pilotdeps/modal').is_dir():
        os.environ['PYTHONPATH']=str(TOOLS/'pilotdeps')
    else:
        python=Path(sys.executable)
    os.execv(str(python),[str(python),'community.py'])


if __name__=='__main__':
    main()
