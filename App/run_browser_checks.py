"""Run browser checks with an isolated, process-local HTTP server."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import runpy
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from unittest.mock import patch

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor
import launch
import ports


@contextmanager
def test_server():
    with TemporaryDirectory() as tmp, ports.reserve(0) as sock:
        host, port = sock.getsockname()
        server = uvicorn.Server(uvicorn.Config(editor.app, host=host, port=port,
                                log_config=None, access_log=False, proxy_headers=False))
        errors = []

        def serve():
            try:
                launch.run_server(server, sock)
            except BaseException as exc:
                errors.append(exc)

        # Never publish a marker or connect to a real amp in a browser check.
        with (patch.object(editor, "ORIGIN", ports.origin(port)),
              patch.object(editor, "SAVED", Path(tmp) / "Presets"),
              patch.object(editor, "SETTINGS", Path(tmp) / "settings.json"),
              patch.object(editor.ble_probe, "connect", side_effect=AssertionError("Real BLE disabled"))):
            thread = Thread(target=serve, daemon=True, name="test-http")
            thread.start()
            try:
                deadline = monotonic() + 10
                while not server.started:
                    if not thread.is_alive() or monotonic() >= deadline:
                        raise RuntimeError("Test server failed to start")
                    sleep(0.02)
                yield editor.ORIGIN
            finally:
                server.should_exit = True
                thread.join(5)
                if thread.is_alive():
                    raise RuntimeError("Test server did not stop within five seconds")
                if errors:
                    raise RuntimeError("Test server failed") from errors[0]
                if not server.started or server.server_state.connections:
                    raise RuntimeError("Incomplete test server lifecycle")


if __name__ == "__main__":
    checks = {p.stem: p for p in Path(__file__).resolve().parent.glob("check_*.py")}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checks", choices=sorted(checks), nargs="+")
    parser.add_argument("--gear-screenshots", type=Path, metavar="DIR")
    args = parser.parse_args()
    for name in args.checks:
        with test_server() as origin:
            print(f"{name} at {origin}", flush=True)
            argv = [str(checks[name])]
            if name == "check_gear" and args.gear_screenshots is not None:
                argv.append(str(args.gear_screenshots))
            with patch.object(sys, "argv", argv):
                runpy.run_path(argv[0], run_name="__main__")
        print("Test server stopped", flush=True)
