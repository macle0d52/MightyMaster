"""Run the standalone editor on its own loopback origin."""
import argparse
import os
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor
import ports


class EditorServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            ports.publish(sockets[0].getsockname()[1], editor.INSTANCE)
            if args.no_browser:
                return
            print(f"Mighty Master is ready at {editor.ORIGIN}/. Press Ctrl+C to stop.")
            try:
                os.startfile(editor.ORIGIN + "/")
            except OSError:
                print("Open the address above in your browser.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ports.choose(ports.configured()) as sock:
        host, port = sock.getsockname()
        editor.ORIGIN = ports.origin(port)
        print(f"Editor: {editor.ORIGIN}/", flush=True)
        config = uvicorn.Config(editor.app, host=host, port=port,
                                access_log=False, proxy_headers=False)
        try:
            EditorServer(config).run(sockets=[sock])
        finally:
            ports.unpublish(editor.INSTANCE)
