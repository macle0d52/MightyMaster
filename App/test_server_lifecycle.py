"""Loopback server teardown regressions. No browser or real hardware needed."""
from http.client import HTTPConnection
import socket
import unittest
from urllib.parse import urlsplit

import editor
from run_browser_checks import test_server as isolated_server


class ServerLifecycleTests(unittest.TestCase):
    def exercise(self, fail):
        previous = editor.ORIGIN
        with isolated_server() as origin:
            self.address = ("127.0.0.1", urlsplit(origin).port)
            self.assertEqual(editor.ORIGIN, origin)
            client = HTTPConnection(*self.address, timeout=3)
            self.addCleanup(client.close)
            client.request("GET", "/health")
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            response.read()
            # Leave a keep-alive connection open during teardown.
            if fail:
                raise AssertionError("simulated browser failure")

        self.assertEqual(editor.ORIGIN, previous)

    def assert_stopped(self):
        with socket.socket() as probe:
            probe.settimeout(1)
            self.assertNotEqual(probe.connect_ex(self.address), 0)

    def test_normal_exit(self):
        self.exercise(False)
        self.assert_stopped()

    def test_failed_check_still_stops_server(self):
        previous = editor.ORIGIN
        with self.assertRaisesRegex(AssertionError, "simulated browser failure"):
            self.exercise(True)
        self.assertEqual(editor.ORIGIN, previous)
        self.assert_stopped()
