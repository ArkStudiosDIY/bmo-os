"""Regression coverage for python-aidot's no-argument refresh callback."""
import ast
import json
import os
from pathlib import Path
import tempfile
import unittest


class SessionRefreshTests(unittest.TestCase):
    def test_refresh_saves_current_token_without_callback_arguments(self):
        source = Path(__file__).resolve().parents[1] / 'bmo/aidot_worker.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                     and node.name in ('save', 'persist_refreshed_session')]
        namespace = {'os': os, 'json': json, 'tempfile': tempfile}
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(source), 'exec'), namespace)

        class Client:
            login_info = {'access_token': 'before'}
            def set_token_fresh_cb(self, callback):
                self.callback = callback

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'private/session.json'
            client = Client()
            namespace['persist_refreshed_session'](client, path)
            client.login_info = {'access_token': 'after', 'refresh_token': 'refreshed'}
            client.callback()
            self.assertEqual(json.loads(path.read_text()), client.login_info)
            if os.name != 'nt':
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
