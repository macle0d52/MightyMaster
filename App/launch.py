"""Run the standalone editor on its own loopback origin."""
import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import ORIGIN, app


class BrowserServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            print(f"Mighty Master is ready at {ORIGIN}/. Press Ctrl+C to stop.")
            try:
                os.startfile(ORIGIN + "/")
            except OSError:
                print("Open the address above in your browser.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    url = urlsplit(ORIGIN)
    server = uvicorn.Server if args.no_browser else BrowserServer
    server(uvicorn.Config(app, host=url.hostname, port=url.port,
                          access_log=False, proxy_headers=False)).run()
