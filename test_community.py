import unittest
from unittest.mock import patch
import community


class CommunityTests(unittest.TestCase):
    @patch('community.send')
    @patch('server.evaluate')
    def test_success(self, evaluate, send):
        send.side_effect=[dict(id='job',lease='lease',code='submitted'),{}]
        evaluate.return_value=(.15,1e-9,.2)
        self.assertTrue(community.process_one())
        evaluate.assert_called_once_with('poisson','submitted','modal')
        send.assert_called_with('finish',dict(id='job',lease='lease',state='accepted',
                                             ms=.15,error=1e-9,reference_ms=.2))

    @patch('community.send')
    @patch('server.evaluate')
    def test_error_is_private(self, evaluate, send):
        send.side_effect=[dict(id='job',lease='lease',code='submitted'),{}]
        evaluate.side_effect=ValueError('private diagnostic')
        community.process_one()
        send.assert_called_with('finish',dict(id='job',lease='lease',state='failed'))

    @patch('community.send',return_value=None)
    @patch('server.evaluate')
    def test_empty_queue(self,evaluate,send):
        self.assertFalse(community.process_one())
        evaluate.assert_not_called()

    def test_diagnosis(self):
        import ssl
        import socket
        from urllib.error import URLError, HTTPError
        for reason, label in [(ssl.SSLCertVerificationError('private'), 'TLS'),
                              (socket.gaierror('private'), 'DNS'),
                              (TimeoutError('private'), 'timed out'),
                              (ConnectionResetError(54, 'private'), 'errno 54')]:
            msg = community.diagnosis(URLError(reason))
            self.assertIn(label, msg)
            self.assertNotIn('private', msg)
        self.assertIn('HTTP 403', community.diagnosis(HTTPError('',403,'private',{},None)))

    @patch('community.urllib.request.build_opener')
    def test_verified_client(self, build):
        import ssl
        try:
            import certifi
        except ImportError:
            self.skipTest('Install requirements-modal.txt for TLS test')
        community.api_client.cache_clear()
        self.addCleanup(community.api_client.cache_clear)
        with patch('community.ssl.create_default_context',
                   return_value=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)):
            community.api_client()
        redirect, https = build.call_args.args
        self.assertIsNone(redirect.redirect_request())
        self.assertTrue(https._context.check_hostname)
        self.assertEqual(https._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertGreater(https._context.cert_store_stats()['x509_ca'], 0)

    @patch.dict('os.environ', SCIBENCH_RUNNER_KEY='x'*64)
    @patch('community.api_client')
    def test_coordinator_identifies_itself(self, client):
        client.return_value.open.return_value.__enter__.return_value.read.return_value = b'null'
        self.assertIsNone(community.send('claim', {}))
        req = client.return_value.open.call_args.args[0]
        self.assertTrue(req.get_header('User-agent').startswith('SciBenchmark-Coordinator/'))
        self.assertEqual(req.get_header('Authorization'), 'Bearer ' + 'x'*64)

    def test_forbidden_source(self):
        from io import BytesIO
        from urllib.error import HTTPError
        for body, expected in [(b'error code: 1010', 'Cloudflare'),
                               (b'{"message":"Forbidden"}', 'Worker rejected'),
                               (b'private', 'access denied')]:
            msg = community.diagnosis(HTTPError('', 403, '', {}, BytesIO(body)))
            self.assertIn(expected, msg)
            self.assertNotIn('private', msg)
