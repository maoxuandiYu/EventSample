"""Run the browser suite against an isolated instance on an ephemeral port."""

import os
import subprocess
from threading import Thread

from backend.paths import ROOT
from backend.server import create_server


def main():
    with create_server(0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            subprocess.run(
                ["node", "workbench.cjs"],
                cwd=ROOT / "tests" / "e2e",
                env={**os.environ, "EVENTSAMPLE_URL": url},
                check=True,
            )
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
