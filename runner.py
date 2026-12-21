"""One disposable process per implementation. Only run trusted code outside Docker."""
import contextlib
import json
import os
import sys
import time
import numpy as np


def measure(job):
    scope = {}
    exec(compile(job['code'], 'solver.py', 'exec'), scope)
    solve = scope['solve']
    records = []
    for case in job['inputs']:
        def fresh():
            return [np.array(arg, dtype=float) if isinstance(arg,list) else arg for arg in case]
        solve(*fresh())
        for _ in range(5):
            args = fresh()
            start = time.perf_counter_ns()
            answer = solve(*args)
            elapsed = time.perf_counter_ns()-start
            values = np.asarray(answer)
            if values.ndim != 1 or values.size > 2048 or values.dtype.kind not in 'fiu':
                raise ValueError('Return a real 1D vector.')
            records.append([elapsed, values.astype(float).tolist()])
    return records


if __name__ == '__main__':
    try:
        with open(os.devnull,'w') as sink, contextlib.redirect_stdout(sink):
            records = measure(json.load(sys.stdin))
        print(json.dumps(records, allow_nan=False))
    except Exception as exc:
        print(json.dumps({'error':f'{type(exc).__name__} — {str(exc)[:180]}'}))
