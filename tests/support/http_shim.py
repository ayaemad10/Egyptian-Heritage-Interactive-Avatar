"""TEST INFRASTRUCTURE ONLY. Serves the routes recorded by fake_fastapi over real HTTP using the standard library, so a
real browser can talk to the REAL handler functions of backend-zakera/app.py and tts-service/app.py. It also applies the
CORS allow-list those apps configured. It is NOT FastAPI/Starlette/uvicorn and does not prove their behaviour."""
import hashlib
import inspect
import json
import threading
import typing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import fake_fastapi as ff

LOG: list[dict] = []          # every request seen, for assertions
WAV_LOG: list[dict] = []      # sha256 of every /tts response body


def _cors(app):
    for _cls, kw in app.middleware:
        return kw
    return {}


def make_server(app, port, static: dict | None = None, static_dirs: dict | None = None, extra: dict | None = None):
    routes = {(m, p): fn for m, p, fn in app.routes}
    cors = _cors(app)
    static, static_dirs, extra = static or {}, static_dirs or {}, extra or {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _cors_headers(self):
            origin = self.headers.get("Origin")
            if origin and origin in cors.get("allow_origins", []):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Headers", ", ".join(cors.get("allow_headers", [])))
                self.send_header("Access-Control-Allow-Methods", ", ".join(cors.get("allow_methods", [])))
                if cors.get("expose_headers"):
                    self.send_header("Access-Control-Expose-Headers", ", ".join(cors["expose_headers"]))

        def _send(self, status, body: bytes, ctype):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self._cors_headers()
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204); self._cors_headers(); self.end_headers()

        def _static(self, path):
            if path in static:
                f, ctype = static[path]
                return self._send(200, Path(f).read_bytes(), ctype)
            for prefix, d in static_dirs.items():
                if path.startswith(prefix):
                    f = Path(d) / path[len(prefix):]
                    if f.is_file() and Path(d).resolve() in f.resolve().parents:
                        ctype = {"glb": "model/gltf-binary", "bin": "application/octet-stream"}.get(f.suffix[1:], "application/octet-stream")
                        return self._send(200, f.read_bytes(), ctype)
            self._send(404, b"not found", "text/plain")

        def _dispatch(self, method):
            path = self.path.split("?")[0]
            LOG.append({"port": port, "method": method, "path": path, "origin": self.headers.get("Origin")})
            if (method, path) in extra:
                return self._send(200, json.dumps(extra[(method, path)]()).encode(), "application/json")
            fn = routes.get((method, path))
            if fn is None:
                return self._static(path) if method == "GET" else self._send(404, b"{}", "application/json")
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                kwargs = {}
                hints = typing.get_type_hints(fn)
                for name, p in inspect.signature(fn).parameters.items():
                    if isinstance(p.default, ff.HeaderInfo):
                        kwargs[name] = self.headers.get(name.replace("_", "-"), p.default.default)
                    elif inspect.isclass(hints.get(name)) and issubclass(hints[name], ff.BaseModel):
                        kwargs[name] = hints[name](**json.loads(raw or b"{}"))
                result = fn(**kwargs)
            except ff.ValidationError as e:
                return self._send(422, json.dumps({"detail": str(e)}).encode(), "application/json")
            except ff.HTTPException as e:
                return self._send(e.status_code, json.dumps({"detail": e.detail}, ensure_ascii=False).encode(), "application/json")
            if isinstance(result, ff.Response):
                if path == "/tts":
                    WAV_LOG.append({"sha256": hashlib.sha256(result.content).hexdigest(), "bytes": len(result.content)})
                self.send_response(result.status_code)
                self.send_header("Content-Type", result.media_type or "application/octet-stream")
                self.send_header("Content-Length", str(len(result.content)))
                for k, v in result.headers.items():
                    self.send_header(k, v)
                self._cors_headers(); self.end_headers(); self.wfile.write(result.content)
            else:
                self._send(200, json.dumps(result, ensure_ascii=False).encode(), "application/json")

        def do_GET(self): self._dispatch("GET")
        def do_POST(self): self._dispatch("POST")

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
