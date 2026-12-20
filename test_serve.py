"""No sockets, subprocess execution, or provider connections are needed."""
import io
import json
import socket
from email.message import Message
from types import SimpleNamespace
import unittest
from unittest.mock import patch, MagicMock
import serve as s

URL = 'https://example.org/water?limit=1'
CHOICE = {'id': 'water-004', 'choice': 0}
ROUTES = {'water-004': [URL]}


def handler():
    h = object.__new__(s.Handler)
    h.server = SimpleNamespace(server_port=8766, routes=ROUTES)
    h.headers = Message()
    h.path = '/api/try'
    h.headers['Host'] = 'localhost:8766'
    h.headers['Origin'] = 'http://localhost:8766'
    h.headers['Content-Type'] = 'application/json'
    body = json.dumps(CHOICE).encode()
    h.headers['Content-Length'] = str(len(body))
    h.rfile = io.BytesIO(body)
    h.send_bytes = MagicMock()
    h.command = 'POST'
    return h


class TestServer(unittest.TestCase):
    def setUp(self):
        s.NEXT.clear()
        s.ACTIVE.clear()

    def test_same_origin(self):
        for origin in ('http://127.0.0.1:8766', 'http://localhost:123', 'null', None):
            h = handler()
            del h.headers['Origin']
            if origin:
                h.headers['Origin'] = origin
            h.do_POST()
            self.assertEqual(h.send_bytes.call_args.args[0], 403)
        h = handler()
        h.headers.replace_header('Host', '127.0.0.1:8766')
        h.headers.replace_header('Origin', 'http://127.0.0.1:8766')
        self.assertTrue(h.allowed(True))
        h.headers['Host'] = 'localhost:8766'
        self.assertFalse(h.allowed(True))

    def test_selection(self):
        self.assertEqual(s.choose(ROUTES, CHOICE), URL)
        for v in [dict(CHOICE, choice=x) for x in (-1, True, 1, 0.0, '0')]+[dict(CHOICE,url=URL), {}, None]:
            with self.assertRaises(s.Problem):
                s.choose(ROUTES, v)

    def test_post(self):
        with patch('serve.resolve',return_value='1.1.1.1'), patch('serve.curl',return_value=(0,b'[1]\n200\tapplication/json')) as get:
            h = handler()
            h.do_POST()
            get.assert_called_once_with(URL,'example.org','1.1.1.1')
            status, body, *_ = h.send_bytes.call_args.args
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body),dict(http=200,data=[1],url=URL))

    def test_limits(self):
        for name,value,status in [('Content-Type','text/plain',415),('Content-Length',str(s.MAX_INPUT+1),413)]:
            h = handler()
            h.headers.replace_header(name, value)
            h.do_POST()
            self.assertEqual(h.send_bytes.call_args.args[0], status)

    def test_static(self):
        h = handler()
        for p in ('/serve.py','/routes.json','/../index.html','/directory/'):
            h.path = p
            h.do_GET()
            self.assertEqual(h.send_bytes.call_args.args[0],404)
        with patch('pathlib.Path.read_bytes',return_value=b'html'):
            h.path = '/'
            h.do_GET()
            self.assertEqual(h.send_bytes.call_args.args[0],200)

    def test_addresses(self):
        for u in ['http://example.org/',URL+'&api-key=secret','https://alice@example.org','https://example.org:81/']:
            with self.assertRaises(s.Problem):
                s.check_url(u)
        for addr in ('127.0.0.1','10.0.0.1','169.254.169.254','::1'):
            with patch('socket.getaddrinfo',return_value=[(socket.AF_INET,1,6,'',(addr,443))]), self.assertRaises(s.Problem):
                s.resolve('example.org')

    def test_decode(self):
        self.assertEqual(s.decode(0,b'{}\n200\tapplication/geo+json;charset=utf-8'), (200,{}))
        for code,b,status in [(0,b'{}\n302\tapplication/json',502),(0,b'{}\n200\ttext/html',502),(28,b'',504),(63,b'',502),(0,b'{}\n429\ttext/html',429),(0,b'{bad}\n200\tapplication/json',502)]:
            with self.assertRaises(s.Problem) as err:
                s.decode(code,b)
            self.assertEqual(err.exception.status,status)

    def test_limits_and_cooldown(self):
        with s.slot('host'):
            with self.assertRaises(s.Problem) as err:
                with s.slot('host'):
                    pass
            self.assertEqual(err.exception.status,503)
        with self.assertRaises(s.Problem) as err:
            with s.slot('host'):
                pass
        self.assertEqual(err.exception.status,429)

    def test_curl_flags(self):
        with patch('serve.subprocess.Popen') as launch:
            proc = launch.return_value.__enter__.return_value
            proc.stdout = io.BytesIO(b'{}\n200\tapplication/json')
            proc.wait.return_value = 0
            s.curl(URL,'example.org','1.1.1.1')
            cmd = launch.call_args.args[0]
            self.assertEqual(cmd[:2],['/usr/bin/curl','--disable'])
            self.assertIn('example.org:443:1.1.1.1',cmd)
            self.assertNotIn('--location',cmd)
            self.assertNotIn('--insecure',cmd)
            self.assertEqual(launch.call_args.kwargs['env'],{'LC_ALL':'C'})


if __name__ == '__main__':
    unittest.main()
