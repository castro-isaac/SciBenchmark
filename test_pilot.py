"""Offline contract tests. Never provision cloud resources."""
import json
import socket
import threading
from http.client import HTTPConnection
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
        self.assertEqual(set(catalog),set(server.PROBLEMS))
        self.job = dict(key='poisson',author='Local',method='Example',code=catalog['poisson']['starter'])

    def test_private_job(self):
        # Only execute the bundled baseline here, never arbitrary user code.
        before = server.catalog()
        job = server.submit(self.job)
        with self.assertRaises(server.Busy):
            server.submit(self.job)
        def simulated_vm(payload,reference):
            task = json.loads(payload)
            self.assertEqual(set(task),{'code','inputs'})
            self.assertEqual(len(task['inputs']),5)
            self.assertTrue(all(len(case)==1 for case in task['inputs']))
            return measure(task), measure(json.loads(reference)) if reference else None
        with patch('modal_runner.run',side_effect=simulated_vm) as remote:
            server.queue.process(server.evaluate)
            self.assertEqual(remote.call_count,2)
            self.assertNotEqual(*remote.call_args_list)
        result = server.queue.read(job['id'])
        self.assertEqual(result['state'],'accepted')
        self.assertLess(result['error'],1e-12)
        self.assertAlmostEqual(result['speedup'],result['reference_ms']/result['ms'])
        self.assertGreater(result['reference_ms'],0)
        self.assertEqual(before,server.catalog())
        with server.queue.connection() as db:
            self.assertIsNone(db.execute('SELECT code FROM jobs').fetchone()[0])
            self.assertEqual(db.execute('SELECT count(*) FROM runs').fetchone()[0],0)

    def test_reference_precedes_submission(self):
        sdk = MagicMock()
        vm = sdk.Sandbox.create.return_value
        with patch('modal_runner.invoke',side_effect=['reference','solver']) as invoke:
            self.assertEqual(modal_runner.execute(sdk,'user','baseline'),('solver','reference'))
            self.assertEqual([c.args[-1] for c in invoke.call_args_list],['baseline','user'])
            self.assertTrue(all(c.args[0] is vm for c in invoke.call_args_list))
        vm.terminate.assert_called_once()

    @patch.dict('os.environ', SCIBENCH_SOLVER_IMAGE='im-test')
    def test_cloud_isolation(self):
        sdk = MagicMock()
        with patch('modal_runner.invoke', return_value=[]):
            modal_runner.execute(sdk, 'submission')
        sdk.Image.from_id.assert_called_once_with('im-test')
        args = sdk.Sandbox.create.call_args.kwargs
        self.assertIs(args['image'], sdk.Image.from_id.return_value)
        self.assertEqual(args['runtime'], 'vm')
        self.assertTrue(args['block_network'])
        self.assertEqual(args['timeout'], 30)
        self.assertNotIn('secrets', args)
        self.assertNotIn('env', args)

    def test_failed_reference(self):
        with patch('modal_runner.run',return_value=([],None)):
            with self.assertRaisesRegex(ValueError,'reference failed'):
                server.evaluate('poisson',self.job['code'],'modal')

    def test_speedup(self):
        job = server.submit(self.job)
        server.queue.process(lambda *args:(.04,1e-8,.06))
        self.assertAlmostEqual(server.queue.read(job['id'])['speedup'],1.5)
        self.assertEqual(server.queue.read()[0]['reference_ms'],.06)

    def test_idle_browser_connection(self):
        with server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as http:
            worker = threading.Thread(target=http.serve_forever,daemon=True)
            worker.start()
            try:
                with socket.create_connection(http.server_address,timeout=2):
                    client = HTTPConnection(*http.server_address,timeout=2)
                    try:
                        client.request('GET','/api/catalog',headers={'Host':f'127.0.0.1:{server.PORT}'})
                        response = client.getresponse()
                        self.assertEqual(response.status,200)
                        self.assertEqual(json.load(response)['mode'],'modal')
                    finally:
                        client.close()
            finally:
                http.shutdown()
                worker.join()

    def test_limits(self):
        with self.assertRaises(ValueError):
            server.submit(dict(self.job,key='missing'))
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
        with patch('modal_runner.run',side_effect=ValueError('Provider unavailable')), patch('server.subprocess.run') as local:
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
        self.assertEqual(modal_runner.execute(sdk,'{}'),([],None))
        params = sdk.Sandbox.create.call_args.kwargs
        self.assertTrue(params['block_network'])
        self.assertEqual(params['runtime'],'vm')
        self.assertEqual(params['timeout'],30)
        self.assertNotIn('secrets',params)
        self.assertNotIn('volumes',params)
        proc.stdin.write.assert_called_once_with(b'{}')
        vm.terminate.assert_called_once()

    def test_vm_cleanup_on_failure(self):
        for output,status in [([b'x'*(modal_runner.MAX_BYTES+1)],0),([b'[]'],1),([b'bad'],0)]:
            sdk = MagicMock()
            vm = sdk.Sandbox.create.return_value
            proc = vm.exec.return_value
            proc.stdout,proc.wait.return_value = output,status
            with self.assertRaises(ValueError):
                modal_runner.execute(sdk,'{}')
            vm.terminate.assert_called_once()

    def test_all_community_starters(self):
        def simulated(payload,reference):
            def run(data):
                records = measure(json.loads(data))
                self.assertLess(len(json.dumps(records)), modal_runner.MAX_BYTES)
                return records
            return run(payload), run(reference) if reference else None
        with patch('modal_runner.run',side_effect=simulated):
            for key,p in server.PROBLEMS.items():
                with self.subTest(key=key):
                    code = server.source(p,next(iter(p['methods'].values())))
                    ms,error,baseline = server.evaluate(key,code,'modal')
                    self.assertLess(error,1e-10)
                    self.assertGreater(min(ms,baseline),0)
