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
