"""Run the standalone editor on its own loopback origin."""
import argparse
import asyncio
import logging
import os
import signal
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor
import ports


log = logging.getLogger("mighty_master")


class EditorServer(uvicorn.Server):
    open_browser = False

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            ports.publish(sockets[0].getsockname()[1], editor.INSTANCE)
            log.info("Mighty Master is ready at %s/. Press Ctrl+C to stop.", editor.ORIGIN)
            if not self.open_browser:
                return
            try:
                os.startfile(editor.ORIGIN + "/")
            except OSError:
                log.warning("Open the address above in your browser.")


def run_server(server, sock):
    # Windows Proactor can raise WSAEINVAL on shutdown of an already
    # disconnected Chrome socket before detaching it from Server.wait_closed.
    # Limit the selector loop to the server. Playwright needs its own loop.
    asyncio.run(server.serve(sockets=[sock]), loop_factory=asyncio.SelectorEventLoop)


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s.%(msecs)03d %(levelname)s: %(message)s",
                        datefmt="%Y-%m-%d %H:%M:%S")
    logging.getLogger("bleak").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ports.choose(ports.configured()) as sock:
        host, port = sock.getsockname()
        editor.ORIGIN = ports.origin(port)
        config = uvicorn.Config(editor.app, host=host, port=port,
                                access_log=False, proxy_headers=False, log_config=None)
        try:
            server = EditorServer(config)
            server.open_browser = not args.no_browser
            run_server(server, sock)
        finally:
            ports.unpublish(editor.INSTANCE)


if __name__ == "__main__":
    # Uvicorn replays the signal after graceful shutdown. Treat Ctrl+Break
    # like Ctrl+C so the runtime marker is removed by main's finally block.
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    try:
        main()
    except KeyboardInterrupt:
        pass
