import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import server as s


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        s.DB = Path(cls.tmp.name)/'test.sqlite3'
        s.MODE = 'trusted'
        s.setup()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def request(self, path, data=None, token=s.TOKEN):
        host = f'127.0.0.1:{s.PORT}'
        method = 'GET' if data is None else 'POST'
        body = json.dumps(data).encode()
        request = (f'{method} {path} HTTP/1.0\r\nHost: {host}\r\nOrigin: http://{host}\r\n'
                   f'X-Run-Token: {token}\r\nContent-Length: {len(body)}\r\n\r\n').encode()+body
        sock = Mock()
        sock.makefile.return_value = io.BytesIO(request)
        s.Handler(sock,('127.0.0.1',1234),None)
        return b''.join(c.args[0] for c in sock.sendall.call_args_list)

    def test_catalog(self):
        data = json.loads(self.request('/api/catalog').split(b'\r\n\r\n')[1])
        self.assertEqual(len(data['problems']),5)
        for p in data['problems'].values():
            self.assertTrue(any(r['error']<1e-12 for r in p['runs']))

    def test_submit(self):
        job = dict(author='Test',method='Rotation',key='ode',code=s.catalog()['problems']['ode']['starter'])
        self.assertIn(b'403 Forbidden',self.request('/api/runs',job,'wrong'))
        self.assertIn(b'201 Created',self.request('/api/runs',job))
        self.assertIn(b'Rotation',self.request('/api/catalog'))

    def test_bad_output(self):
        for body in ('return [0,0]','return [1]','return [np.nan,0]','return state *'):
            job = dict(author='Test',method='bad',key='ode',code=s.source(s.PROBLEMS['ode'],body))
            self.assertIn(b'400 Bad Request',self.request('/api/runs',job))
        self.assertFalse(any(r['method']=='bad' for r in s.catalog()['problems']['ode']['runs']))

    def test_static_allowlist(self):
        self.assertIn(b'404 Not Found',self.request('/scores.sqlite3'))
        self.assertIn(b'SciBenchmark',self.request('/'))

    def test_worst_and_median(self):
        suite = list(s.cases('ode'))
        rows = [[i+1,ref.tolist()] for i,(_,ref) in enumerate(suite) for _ in range(5)]
        rows[-1][1] = (suite[-1][1]*1.01).tolist()
        ms,error = s.score(rows,suite)
        self.assertAlmostEqual(error,.01)
        self.assertAlmostEqual(ms,3e-6)

if __name__=='__main__':
    unittest.main()
