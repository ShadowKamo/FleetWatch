"""Local-only FleetWatch HTTP server (Python 3.10+, standard library)."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import json
import threading
from fleet import Fleet

ROOT = Path(__file__).resolve().parent
fleet = Fleet()
lock = threading.RLock()

class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, body, mime, status=200, download=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if download: self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(body)

    def json(self, data, status=200):
        self.send_bytes(json.dumps(data).encode(), "application/json", status)

    def do_GET(self):
        routes={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8")}
        if self.path in routes:
            name,mime=routes[self.path]
            return self.send_bytes((ROOT/name).read_bytes(),mime)
        with lock:
            if self.path == "/api/state": return self.json(fleet.snapshot())
            if self.path == "/api/report": return self.send_bytes(fleet.report().encode(),"text/markdown; charset=utf-8",download="shift-handoff.md")
        self.json({"error":"Not found"},404)

    def do_POST(self):
        if self.headers.get_content_type() != "application/json":
            return self.json({"error":"Expected JSON"},415)
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0 < length <= 4096: raise ValueError("Invalid request length")
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict): raise ValueError("Expected object")
            with lock:
                if self.path=="/api/restart": fleet.restart(data["machine"])
                elif self.path=="/api/inject": fleet.inject(data["machine"],data["fault"])
                elif self.path=="/api/acknowledge": fleet.acknowledge(data["id"])
                elif self.path=="/api/threshold":
                    value=data["value"]
                    if type(value) is not int or not 70 <= value <= 95: raise ValueError("Threshold must be an integer from 70 to 95")
                    fleet.threshold=value
                    fleet.log(f"Thermal threshold updated to {value} C")
                    fleet.step()
                else: return self.json({"error":"Not found"},404)
                return self.json({"ok":True})
        except (ValueError, KeyError, TypeError) as exc:
            self.json({"error":str(exc)},400)

    def log_message(self, fmt, *args):
        if self.path != "/api/state": super().log_message(fmt,*args)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    stop=threading.Event()
    def update():
        while not stop.wait(2):
            with lock: fleet.step()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        threading.Thread(target=update,daemon=True).start()
        print(f"FleetWatch: http://127.0.0.1:{args.port}",flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
        finally: stop.set()

if __name__=="__main__": main()
