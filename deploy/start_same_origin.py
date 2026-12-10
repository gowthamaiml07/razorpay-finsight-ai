"""Supervise the internal API, Next standalone server and streaming public edge."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import time


NGINX_CONFIG = Path("/tmp/finsight-nginx.conf")


def main() -> int:
    port = int(os.environ.get("PORT", "10000"))
    if not 1024 <= port <= 65535 or port in {3000, 8010}:
        raise SystemExit("Choose an unprivileged public port distinct from the internal listeners.")
    template = Path(__file__).with_name("same-origin.nginx.conf")
    NGINX_CONFIG.write_text(template.read_text(encoding="utf-8").replace("__PORT__", str(port)), encoding="utf-8")
    stopped = False

    def request_stop(_signal, _frame):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    processes = []
    try:
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "app.cloud_start"], cwd="/app/backend",
            env=dict(os.environ, PORT="8010", FINSIGHT_API_LOOPBACK="true"),
        ))
        public_env = {key: value for key, value in os.environ.items() if key in {"PATH", "HOME", "TZ"}}
        processes.append(subprocess.Popen(
            ["node", "--max-old-space-size=96", "server.js"], cwd="/app/web",
            env=dict(public_env, HOSTNAME="127.0.0.1", PORT="3000", NODE_ENV="production"),
        ))
        processes.append(subprocess.Popen(
            ["nginx", "-e", "stderr", "-c", str(NGINX_CONFIG), "-g", "daemon off;"], env=public_env,
        ))
        while not stopped:
            if any(process.poll() is not None for process in processes):
                return 1
            time.sleep(0.25)
        return 0
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
