"""Run python cloud.py to deploy the persistent SciBenchmark schedule."""
import os
from pathlib import Path
import sys
import modal

NAME = 'scibenchmark-coordinator'
KEY = 'SCIBENCH_RUNNER_KEY'
IMAGE = 'SCIBENCH_SOLVER_IMAGE'


def deploy():
    import modal_runner
    if modal.__version__ != '1.7.1':
        raise SystemExit('Install requirements-modal.txt before deploying.')
    os.chdir(Path(__file__).resolve().parent)
    key = (Path.home()/'.scibenchmark'/'coordinator.key').read_text().strip()
    if len(key) < 40:
        raise SystemExit('Missing coordinator credential')
    os.environ.pop(IMAGE, None)
    os.environ[IMAGE] = modal_runner.image_for(modal).build().object_id
    os.environ[KEY] = key
    os.execv(sys.executable, [sys.executable, '-m', 'modal', 'deploy', 'cloud.py'])


if __name__ == '__main__':
    deploy()


app = modal.App(NAME)
image = (modal.Image.debian_slim(python_version='3.13')
         .pip_install('numpy==2.4.4', 'certifi>=2024.7.4')
         .add_local_python_source('community', 'server', 'jobs', 'problems', 'modal_runner'))
settings = dict(image=image, env={IMAGE: os.environ[IMAGE]}, cpu=0.125,
                memory=512, max_containers=1, min_containers=0,
                scaledown_window=2, timeout=150, retries=0)


@app.function(**settings, schedule=modal.Period(seconds=30),
              secrets=[modal.Secret.from_local_environ([KEY])])
def poll():
    import community
    try:
        processed = community.process_one()
    except Exception as exc:
        reason = community.diagnosis(exc)
        raise RuntimeError(reason) from None
    print('Queue poll completed.' if processed else 'Queue idle.')
    return processed


@app.function(**settings)
def smoke(key="poisson"):
    """Private on-demand test with no queue key, public score or user input."""
    import server
    problem = server.PROBLEMS[key]
    code = server.source(problem, next(iter(problem['methods'].values())))
    return server.evaluate(key, code, 'modal')
