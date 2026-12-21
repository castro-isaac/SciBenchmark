"""Outbound-only coordinator for SciBenchmark's shared submission queue."""
from functools import cache
import socket
import ssl
import urllib.error
import json
import os
import time
import urllib.request

import server


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


@cache
def api_client():
    import certifi
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=certifi.where())
    return urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))


def diagnosis(exc):
    # Never print request headers, response bodies or submitted source.
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code == 403:
            try:
                body = exc.read(1024)
            except (OSError, AttributeError):
                body = b''
            if b'error code: 1010' in body:
                return 'HTTP 403 Cloudflare rejected the client signature (1010)'
            if body.strip() == b'{"message":"Forbidden"}':
                return 'HTTP 403 Worker rejected coordinator authorization'
            return 'HTTP 403 access denied upstream or by Worker'
        hint = {404: 'check the Worker route'}
        return f'HTTP {exc.code} ' + hint.get(exc.code, 'from SciBenchmark')
    if isinstance(exc, urllib.error.URLError):
        exc = exc.reason
    if isinstance(exc, ssl.SSLCertVerificationError):
        return 'TLS certificate verification failed'
    if isinstance(exc, socket.gaierror):
        return 'DNS lookup failed'
    if isinstance(exc, TimeoutError):
        return 'connection timed out'
    if isinstance(exc, json.JSONDecodeError):
        return 'invalid JSON from the API'
    if isinstance(exc, OSError) and exc.errno is not None:
        return f'{type(exc).__name__} (errno {exc.errno})'
    return type(exc).__name__


def send(action, data):
    key = os.environ['SCIBENCH_RUNNER_KEY']
    if len(key)<40:
        raise ValueError('Missing coordinator key')
    request = urllib.request.Request('https://scibenchmark.io/api/'+action,
        data=json.dumps(data,allow_nan=False).encode(),
        headers={'User-Agent':'SciBenchmark-Coordinator/1.0 (+https://scibenchmark.io)',
                 'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    with api_client().open(request,timeout=15) as response:
        return json.loads(response.read(131072))


def process_one():
    job = send('claim',{'suite':2})
    if not job:
        return False
    result = dict(id=job['id'],lease=job['lease'],state='failed')
    try:
        code = job['code']
        if isinstance(code,str) and 0<len(code)<=16000:
            ms,error,ref = server.evaluate(job.get('problem','poisson'),code,'modal')
            result.update(state='accepted',ms=ms,error=error,reference_ms=ref)
    except Exception:
        # No solver output, source, error text or credentials enter public responses.
        print('Job failed validation or execution.',flush=True)
    send('finish',result)
    return True


if __name__=='__main__':
    import modal
    if modal.__version__!='1.7.1' or len(os.getenv('SCIBENCH_RUNNER_KEY',''))<40:
        raise SystemExit('Check requirements-modal.txt and SCIBENCH_RUNNER_KEY')
    connected = False
    print('Connecting to SciBenchmark. Ctrl+C to stop. Only Modal executes submissions.',flush=True)
    while True:
        try:
            processed = process_one()
            if not connected:
                print('Coordinator connected to SciBenchmark.', flush=True)
                connected = True
            if not processed:
                time.sleep(20)
        except Exception as exc:
            connected = False
            print('Coordinator unavailable:', diagnosis(exc), 'Retrying in 30 seconds.', flush=True)
            time.sleep(30)
