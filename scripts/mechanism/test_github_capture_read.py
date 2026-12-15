import io
import os
import unittest
from unittest.mock import patch
from urllib.request import Request

from capture_global_spine import NoCredentialRedirect, read


class Response(io.BytesIO):
    status = 200


class GitHubCaptureReadTest(unittest.TestCase):
    def test_authenticated_refs_use_the_existing_reader(self):
        opened = []
        class Opener:
            def open(self, req, timeout):
                opened.append(req)
                return Response(b'{}')
        with patch.dict(os.environ, {'GH_TOKEN': 'fixture-only-reader'}, clear=True), \
             patch('capture_global_spine.urllib.request.build_opener', return_value=Opener()) as opener:
            self.assertEqual(read('https://api.github.com/repos/example/repo/git/ref/heads/main', 10), b'{}')
        self.assertEqual(opened[0].get_header('Authorization'), 'Bearer fixture-only-reader')
        self.assertIsInstance(opener.call_args.args[0], NoCredentialRedirect)

    def test_publishers_raw_files_and_lookalike_hosts_never_receive_the_token(self):
        opened = []
        def public(req, timeout):
            opened.append(req)
            return Response(b'{}')
        urls = ['https://raw.githubusercontent.com/example/repo/main/source.json',
                'https://laws.e-gov.go.jp/', 'https://api.github.com.example.org/',
                'http://api.github.com/', 'https://api.github.com:444/']
        with patch.dict(os.environ, {'GH_TOKEN': 'fixture-only-reader'}, clear=True), \
             patch('capture_global_spine.urllib.request.urlopen', side_effect=public):
            for url in urls:
                self.assertEqual(read(url, 10), b'{}')
        self.assertTrue(all(req.get_header('Authorization') is None for req in opened))

    def test_anonymous_read_and_bounds_remain_supported(self):
        with patch.dict(os.environ, {}, clear=True), \
             patch('capture_global_spine.urllib.request.urlopen', return_value=Response(b'{}')) as opened:
            self.assertEqual(read('https://api.github.com/repos/example/repo', 10), b'{}')
            self.assertIsNone(opened.call_args.args[0].get_header('Authorization'))
        for payload, limit in [(b'', 10), (b'12345', 4)]:
            with patch.dict(os.environ, {}, clear=True), \
                 patch('capture_global_spine.urllib.request.urlopen', return_value=Response(payload)):
                with self.assertRaises(ValueError):
                    read('https://example.org/', limit)

    def test_authenticated_redirects_are_refused(self):
        request = Request('https://api.github.com/repos/example/repo', headers={'Authorization': 'Bearer fixture'})
        with self.assertRaises(ValueError):
            NoCredentialRedirect().redirect_request(request, None, 302, '', {}, 'https://example.org/')


if __name__ == '__main__':
    unittest.main()
