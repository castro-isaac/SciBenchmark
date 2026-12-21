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
