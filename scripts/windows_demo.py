"""Start the native Windows demo from Demo.cmd."""
import argparse
import os
import secrets
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import requests

from prepare_demo import prepare_demo

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "client"
SERVER = ROOT / "server"
DEMO = ROOT / ".demo"


def run(check_only):
    for port in (8000, 3000):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as error:
                raise RuntimeError(f"Port {port} is unavailable. Stop the app using it and try again.") from error

    DEMO.mkdir(exist_ok=True)
    key = DEMO / "secret.key"
    if not key.exists():
        key.write_text(secrets.token_urlsafe(64), encoding="ascii")
    env = dict(os.environ, ENVIRONMENT="development", ENABLE_DEMO_FRAUD_MODEL="false",
               DATABASE_URL="sqlite:///../.demo/events.db", SECRET_KEY=key.read_text(encoding="ascii").strip(),
               NEXT_PUBLIC_API_URL="http://localhost:8000", BACKEND_INTERNAL_URL="http://127.0.0.1:8000",
               ALLOWED_ORIGINS="http://localhost:3000,http://127.0.0.1:3000", NEXT_TELEMETRY_DISABLED="1")

    print("Preparing the dashboard. The first run downloads dependencies.", flush=True)
    if not (CLIENT / "node_modules" / ".package-lock.json").is_file():
        subprocess.run(["npm.cmd", "ci"], cwd=CLIENT, env=env, check=True)
    subprocess.run(["npm.cmd", "run", "build"], cwd=CLIENT, env=env, check=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=SERVER, env=env, check=True)

    processes = []
    try:
        for name, cwd, command in [
            ("server", SERVER, [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]),
            ("client", CLIENT, ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3000"]),
        ]:
            with (DEMO / f"{name}.log").open("wb") as log:
                processes.append(subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT))

        with requests.Session() as session:
            session.trust_env = False
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline and all(p.poll() is None for p in processes):
                try:
                    ready = session.get("http://127.0.0.1:8000/api/v1/ready", timeout=2)
                    if ready.ok and session.get("http://127.0.0.1:3000/login", timeout=2).ok:
                        break
                except requests.RequestException:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError(f"Startup failed. See server.log and client.log in {DEMO}")
            prepare_demo(session, DEMO / "account.json", show_credentials=not check_only)

        if check_only:
            print("Windows demo rehearsal passed.")
        else:
            print("Dashboard: http://localhost:3000/login   |   Walkthrough: DEMO.txt")
            webbrowser.open((ROOT / "baitlock-presentation.html").as_uri())
            webbrowser.open("http://localhost:3000/login")
            input("Keep this window open during the demo. Press Enter to stop both servers. ")
    finally:
        # The Windows virtual-environment launcher can spawn a child python.exe.
        for proc in reversed(processes):
            if proc.poll() is None:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
                proc.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check startup and stop without opening a browser")
    try:
        run(parser.parse_args().check)
    except (OSError, RuntimeError, subprocess.SubprocessError, requests.RequestException) as error:
        sys.exit(str(error))
