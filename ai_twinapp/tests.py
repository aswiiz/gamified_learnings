import json
import os
import threading
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.test import RequestFactory

if not settings.configured:
    settings.configure()

from ai_twinapp import keepalive


class KeepAliveTests(unittest.TestCase):
    def setUp(self):
        keepalive._started = False
        keepalive._stop_event.clear()

    def tearDown(self):
        keepalive._stop_event.set()
        keepalive._started = False

    def test_health_check_returns_ok(self):
        request = RequestFactory().get('/health/')
        response = keepalive.health_check(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {'status': 'ok'})

    def test_is_keepalive_enabled(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(keepalive.is_keepalive_enabled())

        with patch.dict(os.environ, {'RENDER': 'true'}, clear=True):
            self.assertTrue(keepalive.is_keepalive_enabled())

        with patch.dict(os.environ, {'RENDER': 'true', 'KEEPALIVE_ENABLED': 'false'}, clear=True):
            self.assertFalse(keepalive.is_keepalive_enabled())

        with patch.dict(os.environ, {'KEEPALIVE_ENABLED': 'true'}, clear=True):
            self.assertTrue(keepalive.is_keepalive_enabled())

    def test_get_keepalive_url_priority(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(keepalive.get_keepalive_url())

        with patch.dict(os.environ, {'RENDER_EXTERNAL_HOSTNAME': 'ai-twin.onrender.com'}, clear=True):
            self.assertEqual(keepalive.get_keepalive_url(), 'https://ai-twin.onrender.com/health/')

        with patch.dict(
            os.environ,
            {
                'RENDER_EXTERNAL_URL': 'https://custom.onrender.com/',
                'RENDER_EXTERNAL_HOSTNAME': 'ai-twin.onrender.com',
            },
            clear=True,
        ):
            self.assertEqual(keepalive.get_keepalive_url(), 'https://custom.onrender.com/health/')

        with patch.dict(
            os.environ,
            {
                'KEEPALIVE_URL': 'https://override.example.com/ping',
                'RENDER_EXTERNAL_URL': 'https://custom.onrender.com/',
            },
            clear=True,
        ):
            self.assertEqual(keepalive.get_keepalive_url(), 'https://override.example.com/ping')

    def test_get_keepalive_interval(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(keepalive.get_keepalive_interval(), keepalive.DEFAULT_INTERVAL_SECONDS)

        with patch.dict(os.environ, {'KEEPALIVE_INTERVAL_SECONDS': '120'}, clear=True):
            self.assertEqual(keepalive.get_keepalive_interval(), 120)

        with patch.dict(os.environ, {'KEEPALIVE_INTERVAL_SECONDS': '5'}, clear=True):
            self.assertEqual(keepalive.get_keepalive_interval(), keepalive.MIN_INTERVAL_SECONDS)

        with patch.dict(os.environ, {'KEEPALIVE_INTERVAL_SECONDS': 'abc'}, clear=True):
            self.assertEqual(keepalive.get_keepalive_interval(), keepalive.DEFAULT_INTERVAL_SECONDS)

    def test_ping_once_success_and_failure(self):
        ok_resp = MagicMock()
        ok_resp.status = 200
        ok_resp.__enter__.return_value = ok_resp
        ok_resp.__exit__.return_value = False

        self.assertTrue(keepalive.ping_once('https://example.com/health/', opener=lambda req, timeout: ok_resp))

        def failing_opener(req, timeout):
            raise urllib.error.URLError('network down')

        self.assertFalse(keepalive.ping_once('https://example.com/health/', opener=failing_opener))

    def test_keepalive_loop_stops_on_event(self):
        stop_event = threading.Event()
        calls = []

        def fake_ping(url):
            calls.append(url)
            if len(calls) >= 2:
                stop_event.set()

        keepalive.keepalive_loop('https://example.com/health/', 0.01, stop_event=stop_event, ping_fn=fake_ping)
        self.assertEqual(calls, ['https://example.com/health/', 'https://example.com/health/'])

    def test_start_keepalive_starts_once(self):
        with patch.dict(os.environ, {'RENDER': 'true', 'RENDER_EXTERNAL_URL': 'https://ai-twin.onrender.com'}, clear=True):
            with patch('ai_twinapp.keepalive.threading.Thread') as thread_cls:
                self.assertTrue(keepalive.start_keepalive())
                self.assertFalse(keepalive.start_keepalive())
                thread_cls.assert_called_once()
                thread_cls.return_value.start.assert_called_once()
