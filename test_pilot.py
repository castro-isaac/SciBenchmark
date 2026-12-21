"""Offline contract tests. Never provision cloud resources."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import server
import modal_runner
from runner import measure


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.multiple(server, MODE='modal', DB=Path(tmp.name)/'pilot.sqlite',
                               queue=None, create=True)
        state.start()
        self.addCleanup(state.stop)
        with patch('modal_runner.run') as remote:
            server.setup()
            remote.assert_not_called()
        catalog = server.catalog()['problems']
        self.assertEqual(list(catalog),['poisson'])
        self.job = dict(key='poisson',author='Local',method='Example',code=catalog['poisson']['starter'])

    def test_private_job(self):
        # Only execute the bundled baseline here, never arbitrary user code.
        before = server.catalog()
        job = server.submit(self.job)
        with self.assertRaises(server.Busy):
            server.submit(self.job)
        def simulated_vm(payload):
            task = json.loads(payload)
            self.assertEqual(set(task),{'code','inputs'})
            self.assertEqual(len(task['inputs']),5)
            self.assertTrue(all(len(case)==1 for case in task['inputs']))
            return measure(task)
        with patch('modal_runner.run',side_effect=simulated_vm) as remote:
            server.queue.process(server.evaluate)
            self.assertEqual(remote.call_count,2)
            self.assertNotEqual(*remote.call_args_list)
        result = server.queue.read(job['id'])
        self.assertEqual(result['state'],'accepted')
        self.assertLess(result['error'],1e-12)
        self.assertEqual(before,server.catalog())
        with server.queue.connection() as db:
            self.assertIsNone(db.execute('SELECT code FROM jobs').fetchone()[0])
            self.assertEqual(db.execute('SELECT count(*) FROM runs').fetchone()[0],0)

    def test_limits(self):
        with self.assertRaises(ValueError):
            server.submit(dict(self.job,key='heat'))
        for _ in range(10):
            server.submit(self.job)
            server.queue.recover()
        with self.assertRaises(server.Busy):
            server.submit(self.job)
        with server.queue.connection() as db:
            db.execute('UPDATE jobs SET created=0')
        server.submit(self.job)

    def test_no_fallback(self):
        job = server.submit(self.job)
        with patch('modal_runner.run',return_value={'error':'private data'}), patch('server.subprocess.run') as local:
            server.queue.process(server.evaluate)
            local.assert_not_called()
        result = server.queue.read(job['id'])
        self.assertEqual(result['state'],'failed')
        self.assertNotIn('private data',result['message'])

    def test_vm_contract(self):
        sdk = MagicMock()
        vm = sdk.Sandbox.create.return_value
        proc = vm.exec.return_value
        proc.stdout = [b'[',b']']
        proc.wait.return_value = 0
        self.assertEqual(modal_runner.execute(sdk,'{}'),[])
        params = sdk.Sandbox.create.call_args.kwargs
        self.assertTrue(params['block_network'])
        self.assertEqual(params['runtime'],'vm')
        self.assertEqual(params['timeout'],30)
        self.assertNotIn('secrets',params)
        self.assertNotIn('volumes',params)
        proc.stdin.write.assert_called_once_with(b'{}')
        vm.terminate.assert_called_once()

    def test_vm_cleanup_on_failure(self):
        for output,status in [([b'x'*(2**20+1)],0),([b'[]'],1),([b'bad'],0)]:
            sdk = MagicMock()
            vm = sdk.Sandbox.create.return_value
            proc = vm.exec.return_value
            proc.stdout,proc.wait.return_value = output,status
            with self.assertRaises(ValueError):
                modal_runner.execute(sdk,'{}')
            vm.terminate.assert_called_once()
