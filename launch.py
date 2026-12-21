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


SCOPES = ('account:read','user:read','zone:read','workers:write',
          'workers_scripts:write','workers_routes:write','d1:write')


def check_access(reauth=False):
    if not reauth:
        try:
            identity=wr('whoami','--json',read=True)
        except subprocess.CalledProcessError:
            identity={}
        scopes=identity.get('tokenPermissions')
        reauth=not identity.get('loggedIn') or (
            isinstance(scopes,list) and 'workers_scripts:write' not in scopes
            and identity.get('authType','oauth').lower().startswith('oauth'))
    if reauth:
        print('Approve Cloudflare Wrangler access including Workers Scripts in your browser.')
        wr('login','--scopes',*SCOPES)
    print('Checking Cloudflare deployment access before requesting the GitHub secret…')
    try:
        wr('deployments','list','--name',WORKER,'--json',read=True)
    except subprocess.CalledProcessError:
        raise SystemExit('Cloudflare deployment check failed. No GitHub secret was requested. '
                         'Check the account and Workers Scripts permission in the error above.') from None
    print('Cloudflare deployment access confirmed.')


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
            check_access('--reauth' in sys.argv)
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
            Path('bindings.json').write_text(json.dumps(dict(GITHUB_ID='dummy',
                GITHUB_SECRET='dummy',RUNNER_KEY='dummy')))
            wr('deploy','--dry-run','--secrets-file','bindings.json')
        else:
            wr('d1','execute',DATABASE,'--remote','--file=schema.sql','--yes')
            oauth=os.getenv('SCIBENCH_GITHUB_ID','Ov23liM9cP7NNhJVVTxa')
            secret=getpass('GitHub OAuth app client secret (hidden): ').strip()
            if not oauth or len(secret)<20:
                raise SystemExit('Missing OAuth credentials.')
            key=secrets.token_urlsafe(48)
            bundle=Path('bindings.json')
            bundle.write_text(json.dumps(dict(GITHUB_ID=oauth,GITHUB_SECRET=secret,RUNNER_KEY=key)))
            try:
                wr('deploy','--secrets-file',str(bundle))
            except subprocess.CalledProcessError:
                raise SystemExit('Worker deployment failed. See the Wrangler error above. '
                                 'The database is already set up. No coordinator was started.') from None
            finally:
                bundle.unlink(missing_ok=True)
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
    if not keyfile.exists() or '--deploy' in sys.argv or '--reauth' in sys.argv:
        deploy()
    os.environ['SCIBENCH_RUNNER_KEY']=keyfile.read_text().strip()
    python=TOOLS/'pilotenv/bin/python3'
    if python.exists() and (TOOLS/'pilotdeps/modal').is_dir():
        os.environ['PYTHONPATH']=str(TOOLS/'pilotdeps')
    else:
        python=Path(sys.executable)
    os.execv(str(python),[str(python),'community.py'])


if __name__=='__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f'Cloudflare command failed (exit {exc.returncode}). See Wrangler output above.') from None
