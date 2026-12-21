import subprocess
import unittest
from unittest.mock import patch
import launch


class LaunchTests(unittest.TestCase):
    @patch('launch.wr')
    def test_existing_incomplete_oauth_login(self, wr):
        wr.side_effect=[dict(loggedIn=True,authType='OAuth Token',
                             tokenPermissions=['workers:write']),None,[]]
        launch.check_access()
        self.assertIn('workers_scripts:write',wr.call_args_list[1].args)
        self.assertEqual(wr.call_args.args[:2],('deployments','list'))

    @patch('launch.wr')
    def test_sufficient_login(self,wr):
        wr.side_effect=[dict(loggedIn=True,tokenPermissions=list(launch.SCOPES)),[]]
        launch.check_access()
        self.assertEqual(wr.call_count,2)
        self.assertEqual(wr.call_args.args[:2],('deployments','list'))

    @patch('launch.wr')
    def test_forbidden(self,wr):
        wr.side_effect=[None,subprocess.CalledProcessError(1,'wrangler')]
        with self.assertRaisesRegex(SystemExit,'No GitHub secret'):
            launch.check_access(reauth=True)
        self.assertEqual(wr.call_args_list[0].args[:2],('login','--scopes'))
