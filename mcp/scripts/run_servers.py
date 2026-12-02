"""Start every HTTP MCP server as a child process and wait until each accepts connections.

    uv run python -m scripts.run_servers          # runs until Ctrl-C

The stdio knowledge server is not started here: clients spawn it themselves.
`launch()` is also used by the tests and the model eval.
"""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager

from config.servers import ROOT, SERVERS, port
from common.db import init_db

HTTP_SERVERS = [n for n, c in SERVERS.items() if c["transport"] == "streamable_http"]


def _wait_for(p: int, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) == 0:
                return
        time.sleep(0.15)
    raise TimeoutError(f"server on port {p} did not start")


@contextmanager
def launch(env: dict | None = None, quiet: bool = True):
    env = {**os.environ, **(env or {})}
    os.environ.update(env)  # so port()/url() in this process agree with the children
    init_db()  # seed once before three processes race to create the file
    procs = []
    try:
        for name in HTTP_SERVERS:
            procs.append(subprocess.Popen(
                [sys.executable, str(ROOT / SERVERS[name]["script"])],
                cwd=ROOT, env=env,
                stdout=subprocess.DEVNULL if quiet else None,
                stderr=subprocess.DEVNULL if quiet else None,
            ))
        for name in HTTP_SERVERS:
            _wait_for(port(name))
        yield {name: port(name) for name in HTTP_SERVERS}
    finally:
        for p in procs:
            p.send_signal(signal.SIGINT)
        for p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    with launch(quiet=False) as ports:
        for name, p in ports.items():
            print(f"{name:9s} http://127.0.0.1:{p}/mcp")
        print("knowledge (stdio, started by each client)\nCtrl-C to stop.")
        try:
            signal.pause()
        except KeyboardInterrupt:
            pass
