"""Check the real intake deadline and two independent Uvicorn process lifetimes on loopback."""

from http.client import HTTPConnection
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
START = """
import socket, sys, threading, uvicorn
sock = socket.socket()
sock.bind(('127.0.0.1', 0))
server = uvicorn.Server(uvicorn.Config('backend.app:app', access_log=False, log_level='warning'))
def stop():
    sys.stdin.readline()
    server.should_exit = True
threading.Thread(target=stop, daemon=True).start()
print(sock.getsockname()[1], flush=True)
server.run(sockets=[sock])
"""
PATH = "/analyze?pivot_x=0.5026178010471204&pivot_y=0.13286713286713286&expected_width=192&expected_height=144"


def probe(lifetime):
    with subprocess.Popen([sys.executable, "-c", START], cwd=ROOT, text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as server:
        try:
            port = int(server.stdout.readline())
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Server exited before accepting connections")
                check = HTTPConnection("127.0.0.1", port, timeout=2)
                try:
                    check.request("GET", "/health")
                    if check.getresponse().status == 200:
                        break
                except ConnectionRefusedError:
                    time.sleep(.05)
                finally:
                    check.close()
            else:
                raise RuntimeError("No response from the local server")
            if lifetime == 1:
                slow = HTTPConnection("127.0.0.1", port, timeout=80)
                try:
                    start = time.monotonic()
                    slow.request("POST", PATH, b"1", {"Content-Type": "video/webm", "Content-Length": "2"})
                    response = slow.getresponse()
                    elapsed = time.monotonic() - start
                    print(json.dumps(dict(event="incomplete_body", status=response.status, seconds=round(elapsed, 3))), flush=True)
                    assert response.status == 408 and 59 <= elapsed < 80
                finally:
                    slow.close()
            client = HTTPConnection("127.0.0.1", port, timeout=135)
            try:
                start = time.monotonic()
                client.request("POST", PATH, (ROOT / "frontend/public/sample.webm").read_bytes(),
                               {"Content-Type": "video/webm"})
                response = client.getresponse()
                assert response.status == 200
                data = json.loads(response.read())
                report = data["report"]
                assert report["input"]["method"] == "learned" and len(data["trajectory"]) == 201
                print(json.dumps(dict(lifetime=lifetime, status=response.status, frames=len(data["trajectory"]),
                                      seconds=round(time.monotonic()-start, 3),
                                      rmse=report["evaluation"]["future_observed_rmse_rad"])), flush=True)
                return data["trajectory"], report["scientific_decision"], report["evaluation"]
            finally:
                client.close()
        finally:
            server.stdin.close()
            assert server.wait(timeout=15) == 0


if __name__ == "__main__":
    first = probe(1)
    second = probe(2)
    assert first == second
    print(json.dumps(dict(equal_trajectory_decision_evaluation=True)))
