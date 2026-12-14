"""Launch the two loopback services with a verified offline bundle. Never install packages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend"
NEXT = WEB / "node_modules/next/dist/bin/next"
STAMP = WEB / ".next/PHYSIQ-OFFLINE"
SITE = "http://127.0.0.1:3000"
API = "http://127.0.0.1:8000"
ENV = dict(os.environ, NEXT_PUBLIC_API_URL=API, NEXT_TELEMETRY_DISABLED="1",
           PHYSIQ_ORIGINS=SITE, PHYSIQ_SEARCH="hybrid", PHYSIQ_UPLOAD_BUDGET="off")
ENV.pop("PHYSIQ_REVISION", None)
ENV.pop("RENDER_GIT_COMMIT", None)
OPENER = build_opener(ProxyHandler({}))


def digest():
    h = hashlib.sha256(API.encode())
    files = [WEB / name for name in ("package.json", "package-lock.json", "tsconfig.json", "next.config.mjs",
                                     "postcss.config.mjs", ".next/BUILD_ID")]
    for folder in ("app", "components", "public", ".next/static"):
        files.extend(p for p in (WEB / folder).rglob("*") if p.is_file())
    for file in sorted(files):
        h.update(file.relative_to(WEB).as_posix().encode())
        h.update(hashlib.sha256(file.read_bytes()).digest())
    return h.hexdigest()


def preflight():
    node = shutil.which("node")
    if not node or not NEXT.is_file():
        raise RuntimeError("Node 24 and installed frontend dependencies are required.")
    if not subprocess.check_output([node, "-v"], text=True).startswith("v24."):
        raise RuntimeError("Check the required Node 24 installation.")
    subprocess.run([sys.executable, "-c", "import uvicorn, backend.app, cv2, scipy, numpy; "
                    "from physiq.tracker import BobDetector; from physiq.nut import NutDetector; "
                    "BobDetector(); NutDetector()"], cwd=ROOT, check=True, env=ENV)
    for port in (3000, 8000):
        with socket.socket() as sock:
            if os.name == "nt":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind(("127.0.0.1", port))
    return node


def wait_ready(proc, url):
    end = time.monotonic()+45
    while time.monotonic() < end:
        if proc.poll() is not None:
            raise RuntimeError(f"Startup failed for {url}")
        try:
            with OPENER.open(url, timeout=2) as response:
                if response.status == 200:
                    return response.read()
        except OSError:
            time.sleep(.25)
    raise RuntimeError(f"Readiness timeout for {url}")


def stop(proc):
    if proc.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill.exe", "/T", "/F", "/PID", str(proc.pid)], check=False,
                           capture_output=True)
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=10)


def launch():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Build with local dependencies only")
    parser.add_argument("--check", action="store_true", help="Preflight without starting services")
    parser.add_argument("--smoke", action="store_true", help="Test in an isolated headless browser and exit")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    node = preflight()
    if args.build or not STAMP.exists() or STAMP.read_text().strip() != digest():
        if args.check and not args.build:
            raise RuntimeError("Offline bundle missing or changed. Run with --build --check first.")
        subprocess.run([node, NEXT, "build"], cwd=WEB, env=ENV, check=True)
        STAMP.write_text(digest(), encoding="ascii")
    print("Offline bundle verified", STAMP.read_text()[:16], flush=True)
    if args.check:
        return
    processes = []
    try:
        for cmd, directory, url in (
                ([sys.executable, "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000",
                  "--workers", "1", "--no-access-log"], ROOT, API+"/health"),
                ([node, NEXT, "start", "--hostname", "127.0.0.1", "--port", "3000"], WEB, SITE+"/lab")):
            proc = subprocess.Popen(cmd, cwd=directory, env=ENV, stdin=subprocess.DEVNULL,
                                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0)
            processes.append(proc)
            answer = wait_ready(proc, url)
            if url.endswith("health"):
                state = json.loads(answer)
                if state["search"] != "hybrid" or not all(state["model_sha256"].values()):
                    raise RuntimeError("Local model check failed")
        print(f"Laboratory ready at {SITE}/lab", flush=True)
        if args.smoke:
            subprocess.run([node, "--test", "e2e/offline.test.mjs"], cwd=WEB, env=ENV, check=True)
        else:
            if not args.no_browser:
                webbrowser.open(SITE+"/lab")
            while True:
                input("Finish or cancel running analysis, export your report, then press Enter to close. ")
                with OPENER.open(API+"/health", timeout=3) as response:
                    if not json.load(response)["busy"]:
                        break
                print("Analysis is still running.")
    finally:
        for proc in reversed(processes):
            stop(proc)
        print("Local demonstration processes closed.", flush=True)


if __name__ == "__main__":
    try:
        launch()
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt, EOFError) as error:
        print(f"Stopped. {error}", file=sys.stderr)
        raise SystemExit(1) from None
