import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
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
        self.assertEqual(len(data['problems']),10)
        for p in data['problems'].values():
            self.assertTrue(any(r['error']<1e-12 for r in p['runs']))

    def test_snapshot(self):
        page = (s.ROOT/'index.html').read_text()
        data = json.loads(page.split('const snapshot=')[1].splitlines()[0])
        self.assertNotIn('token',data)
        self.assertEqual(data['problems'].keys(),s.PROBLEMS.keys())
        for key,p in s.PROBLEMS.items():
            published = data['problems'][key]
            runs = published['runs']
            self.assertEqual(len(runs),len(p['methods']))
            for r in runs:
                self.assertEqual(r['author'],'SciBenchmark')
                self.assertEqual(r['code'],s.source(p,p['methods'][r['method']]))
                self.assertTrue(r['ms']>0 and 0<=r['error']<=.05)

    def test_new_holdouts(self):
        for key in ('poisson','least','pendulum','simplex','oscillatory'):
            p = s.PROBLEMS[key]
            for name,body in p['methods'].items():
                with self.subTest(problem=key,method=name):
                    s.benchmark(key,s.source(p,body),'trusted',seed=987)

    def test_reference_properties(self):
        np = s.np
        for (f,),u in s.cases('poisson'):
            k = np.fft.fftfreq(32,1/32)
            self.assertAlmostEqual(u.mean(),0)
            computed = np.fft.ifft2(np.fft.fft2(u.reshape(f.shape))*(k[:,None]**2+k**2))
            np.testing.assert_allclose(computed.real,f,atol=1e-10)
        for (A,b),x in s.cases('least'):
            self.assertAlmostEqual(np.linalg.norm(A@x-b),1)
            np.testing.assert_allclose(A.T@(A@x-b),0,atol=1e-8)
        for (state,T),end in s.cases('pendulum'):
            def energy(z):
                return .5*z[1]**2-np.cos(z[0])
            self.assertAlmostEqual(energy(state),energy(end),places=12)
        for (y,),x in s.cases('simplex'):
            self.assertTrue((x>=0).all())
            self.assertAlmostEqual(x.sum(),1)
        for (w,),x in s.cases('oscillatory'):
            np.testing.assert_allclose(x,np.sinc(w/np.pi),atol=1e-14)

    def test_submit(self):
        job = dict(author='Test',method='Rotation',key='ode',code=s.catalog()['problems']['ode']['starter'])
        self.assertIn(b'403 Forbidden',self.request('/api/jobs',job,'wrong'))
        response = self.request('/api/jobs',job)
        self.assertIn(b'202 Accepted',response)
        job_id = json.loads(response.split(b'\r\n\r\n')[1])['id']
        self.assertIn(b'queued',self.request('/api/jobs/'+job_id))
        self.assertTrue(s.queue.process(s.evaluate))
        self.assertIn(b'accepted',self.request('/api/jobs/'+job_id))
        self.assertIn(b'403 Forbidden',self.request('/api/jobs',token='bad'))
        self.assertIn(b'404 Not Found',self.request('/api/jobs/missing'))
        self.assertNotIn(b'def solve',self.request('/api/jobs'))
        self.assertIn(b'Rotation',self.request('/api/catalog'))

    def test_bad_output(self):
        for body in ('return [0,0]','return [1]','return [np.nan,0]','return state *'):
            job = dict(author='Test',method='bad',key='ode',code=s.source(s.PROBLEMS['ode'],body))
            response = self.request('/api/jobs',job)
            job_id = json.loads(response.split(b'\r\n\r\n')[1])['id']
            s.queue.process(s.evaluate)
            self.assertEqual(s.queue.read(job_id)['state'],'failed')
        self.assertFalse(any(r['method']=='bad' for r in s.catalog()['problems']['ode']['runs']))

    def test_queue_cap_and_recovery(self):
        job = dict(author='Test',method='pending',key='ode',code='pass')
        for _ in range(8):
            self.assertIn(b'202 Accepted',self.request('/api/jobs',job))
        self.assertIn(b'429 Too Many Requests',self.request('/api/jobs',job))
        self.assertFalse(s.Queue(s.DB,'docker').read())
        s.queue.recover()
        self.assertFalse(s.queue.process(s.evaluate))
        self.assertTrue(all(j['state']=='failed' for j in s.queue.read() if j['method']=='pending'))

    def test_holdout_gate(self):
        with patch.object(s,'benchmark',side_effect=[(.1,.01),ValueError('bad')]) as run:
            with self.assertRaisesRegex(ValueError,'Fresh-case'):
                s.evaluate('heat','stub','trusted')
            self.assertIn('seed',run.call_args.kwargs)
        for key in s.PROBLEMS:
            self.assertFalse(s.np.array_equal(next(s.cases(key))[1],next(s.cases(key,987))[1]))

    def test_invalid_input(self):
        self.assertIn(b'400 Bad Request',self.request('/api/jobs',{}))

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
