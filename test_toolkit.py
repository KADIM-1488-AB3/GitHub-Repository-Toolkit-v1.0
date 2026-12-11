# Автор та розробник: KAD1M
"""Автоматичні тести без доступу до мережі."""
import base64
import unittest
import ssl
import sys
import types
import urllib.error
from unittest.mock import Mock
from unittest.mock import patch
import github_toolkit as app

class ToolkitTests(unittest.TestCase):
    def test_valid_addresses(self):
        for url in ['owner/repo', 'https://github.com/owner/repo.git', 'git@github.com:owner/repo.git', 'github.com/owner/repo/tree/dev', 'https://github.com/owner/repo?tab=readme', 'ssh://git@github.com/owner/repo.git']:
            with self.subTest(url=url): self.assertEqual(app.parse_repo(url), 'owner/repo')
    def test_invalid_addresses(self):
        for url in ['', 'owner', 'https://example.com/owner/repo', 'https://github.com.evil.test/owner/repo', 'https://user:secret@github.com/owner/repo', 'owner/..', 'owner/repo;rm', 'https://github.com:8080/owner/repo']:
            with self.subTest(url=url), self.assertRaises(ValueError): app.parse_repo(url)
    def test_all_links(self):
        for actions in app.GROUPS.values():
            for name, _, mode, target in actions:
                if mode in ('web','history'):
                    with self.subTest(name=name):
                        url=app.make_url(target,'owner/repo'); self.assertTrue(url.startswith('https://')); self.assertNotIn('{',url)
        self.assertEqual(app.make_url('https://repomix.com/?repo={encoded}','owner/repo'), 'https://repomix.com/?repo=owner%2Frepo')
    def test_tree(self):
        self.assertEqual(app.render_tree(['src/main.py','README.md']), '├── src/\n│   └── main.py\n└── README.md')
        self.assertIn('Показано перші 1',app.render_tree(['a','b'],1))
    @patch('github_toolkit.github_api')
    def test_api_tree(self, api):
        api.side_effect=[{'default_branch':'dev/test'},{'tree':[{'path':'src/a.py','type':'blob'}],'truncated':True}]
        result=app.api_result('owner/repo','tree'); self.assertIn('dev/test',result); self.assertIn('неповне дерево',result)
        api.assert_called_with('owner/repo','/git/trees/dev%2Ftest?recursive=1')
    @patch('github_toolkit.github_api', return_value={'Python':75,'C':25})
    def test_languages(self,api):
        self.assertIn('75.0%',app.api_result('owner/repo','languages'))
    @patch('github_toolkit.github_api', return_value={'encoding':'base64','content':base64.b64encode('Привіт'.encode()).decode()})
    def test_readme(self,api): self.assertEqual(app.api_result('owner/repo','readme'),'Привіт')
    @patch('github_toolkit.github_api', return_value={'full_name':'owner/repo','default_branch':'dev','private':False,'stargazers_count':5})
    def test_info(self,api): self.assertIn('Зірки: 5',app.api_result('owner/repo','info'))
    @patch('github_toolkit.github_api', return_value=[])
    def test_empty_lists(self,api):
        for key in ['commits','contributors','releases','branches']: self.assertTrue(app.api_result('owner/repo',key))
    @patch('github_toolkit.shutil.which', return_value=None)
    def test_missing_program(self,which):
        with self.assertRaisesRegex(RuntimeError,'brew install gource'): app.local_result('owner/repo','gource')
    def test_redirect_guard(self):
        import urllib.request
        with self.assertRaisesRegex(RuntimeError,'Заблоковано'): app.GitHubRedirect().redirect_request(urllib.request.Request('https://api.github.com'),None,302,'',{},'https://example.com')

class TLSTests(unittest.TestCase):
    def test_context_verifies_hostname_and_certificate(self):
        context = app.github_ssl_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertGreater(context.cert_store_stats()['x509_ca'], 0)

    def test_certifi_adds_ca_to_default_context(self):
        fake = types.SimpleNamespace(where=lambda: '/test/ca.pem')
        with patch.dict(sys.modules, {'certifi': fake}), patch.object(app.ssl, 'create_default_context') as factory:
            context = app.github_ssl_context()
            self.assertIs(context, factory.return_value)
            context.load_verify_locations.assert_called_once_with(cafile='/test/ca.pem')

    def test_certifi_optional(self):
        with patch.dict(sys.modules, {'certifi': None}), patch.object(app.ssl, 'create_default_context') as factory:
            self.assertIs(app.github_ssl_context(), factory.return_value)
            factory.return_value.load_verify_locations.assert_not_called()

    def test_tls_error_has_repair_instructions(self):
        error = ssl.SSLCertVerificationError(1, 'certificate verify failed')
        with patch.object(app.urllib.request, 'build_opener') as builder:
            builder.return_value.open.side_effect = urllib.error.URLError(error)
            with self.assertRaisesRegex(RuntimeError, 'pip install --upgrade certifi'):
                app.github_api('owner/repo')
            handlers = builder.call_args.args
            self.assertIsInstance(handlers[0], app.GitHubRedirect)
            self.assertEqual(handlers[1]._context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(handlers[1]._context.check_hostname)

    def test_other_network_errors(self):
        with patch.object(app.urllib.request, 'build_opener') as builder:
            builder.return_value.open.side_effect = urllib.error.URLError('timeout')
            with self.assertRaisesRegex(RuntimeError, 'Помилка мережі: timeout'):
                app.github_api('owner/repo')

if __name__=='__main__': unittest.main()
