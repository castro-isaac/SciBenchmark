"""Opt-in Poisson practice transport. Never fall back to local execution."""
import json
import os
from pathlib import Path

MAX_BYTES = 1024 * 1024


def image_for(modal):
    # The deployed coordinator uses the immutable solver-only image built locally.
    image_id = os.environ.get('SCIBENCH_SOLVER_IMAGE')
    if image_id:
        return modal.Image.from_id(image_id)
    return (modal.Image.debian_slim(python_version='3.13')
            .pip_install('numpy==2.4.4')
            .add_local_file(Path(__file__).with_name('runner.py'), '/runner.py', copy=True))


def invoke(vm, modal, payload):
    proc = vm.exec('python', '-I', '-B', '/runner.py', timeout=10, text=False,
                   stderr=modal.stream_type.StreamType.DEVNULL,
                   env={'OPENBLAS_NUM_THREADS':'1', 'OMP_NUM_THREADS':'1',
                        'MKL_NUM_THREADS':'1'})
    proc.stdin.write(payload.encode())
    proc.stdin.write_eof()
    proc.stdin.drain()
    output = bytearray()
    for chunk in proc.stdout:
        if len(output)+len(chunk)>MAX_BYTES:
            raise ValueError('Output exceeded 1 MiB')
        output.extend(chunk)
    if proc.wait()!=0:
        raise ValueError('Remote solver failed or timed out')
    return json.loads(output)


def execute(modal, payload, reference=None):
    app = modal.App.lookup('scibenchmark-practice', create_if_missing=True)
    vm = modal.Sandbox.create(
        app=app, image=image_for(modal), runtime='vm', block_network=True,
        cpu=(1, 1), memory=(1024, 1024), timeout=30)
    try:
        # Finish the reference process before sending any submission bytes.
        baseline = invoke(vm, modal, reference) if reference is not None else None
        return invoke(vm, modal, payload), baseline
    finally:
        vm.terminate()


def run(payload, reference=None):
    try:
        import modal
        return execute(modal, payload, reference)
    except Exception as exc:
        # Do not include SDK credentials or untrusted output in job messages.
        raise ValueError('Modal run failed. Check account, timeout and output limits.') from exc
