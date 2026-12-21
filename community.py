"""Outbound-only coordinator for SciBenchmark's single-worker Poisson pilot."""
import json
import os
import time
import urllib.request

import server


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(action, data):
    key = os.environ['SCIBENCH_RUNNER_KEY']
    if len(key)<40:
        raise ValueError('Missing coordinator key')
    request = urllib.request.Request('https://scibenchmark.io/api/'+action,
        data=json.dumps(data,allow_nan=False).encode(),
        headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    with urllib.request.build_opener(NoRedirect()).open(request,timeout=15) as response:
        return json.loads(response.read(131072))


def process_one():
    job = send('claim',{})
    if not job:
        return False
    result = dict(id=job['id'],lease=job['lease'],state='failed')
    try:
        code = job['code']
        if isinstance(code,str) and 0<len(code)<=16000:
            ms,error,ref = server.evaluate('poisson',code,'modal')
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
    print('Poisson worker online. Ctrl+C to stop. Only Modal executes submissions.',flush=True)
    while True:
        try:
            if not process_one():
                time.sleep(20)
        except Exception as exc:
            print('Coordinator unavailable:',type(exc).__name__,flush=True)
            time.sleep(30)
