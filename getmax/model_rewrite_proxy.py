"""30 Nov: tiny proxy so YALC (Anthropic SDK) runs on our free OmniRoute models.
YALC asks for claude-* names; this swaps them for a free model and forwards to the router.
Listens on the docker bridge only (172.17.0.1:20130). Stdlib only."""
import json, os, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UP = "http://127.0.0.1:20128"
KEY = os.environ["ROUTER_KEY"]
MAP = {"haiku": "groq/openai/gpt-oss-120b", "default": "groq/openai/gpt-oss-120b"}

class H(BaseHTTPRequestHandler):
    def _fwd(self, method):
        body = self.rfile.read(int(self.headers.get("content-length") or 0)) if method == "POST" else None
        if body:
            try:
                j = json.loads(body)
                m = str(j.get("model", ""))
                if m.startswith("claude"):
                    j["model"] = MAP["haiku"] if "haiku" in m else MAP["default"]
                    j.pop("thinking", None)
                body = json.dumps(j).encode()
            except ValueError:
                pass
        hdr = {"content-type": "application/json", "anthropic-version": self.headers.get("anthropic-version", "2023-06-01"),
               "x-api-key": KEY, "authorization": f"Bearer {KEY}", "user-agent": "getmax-yalc-proxy/1.0"}
        req = urllib.request.Request(UP + self.path, data=body, headers=hdr, method=method)
        try:
            r = urllib.request.urlopen(req, timeout=300)
            code, data, ctype = r.status, r.read(), r.headers.get("content-type", "application/json")
        except urllib.error.HTTPError as e:
            code, data, ctype = e.code, e.read(), "application/json"
        except Exception as e:  # router down / timeout
            code, data, ctype = 503, json.dumps({"type": "error", "error": {"type": "api_error", "message": str(e)}}).encode(), "application/json"
        self.send_response(code); self.send_header("content-type", ctype); self.send_header("content-length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self): self._fwd("POST")
    def do_GET(self): self._fwd("GET")
    def log_message(self, *a): pass

ThreadingHTTPServer(("172.17.0.1", 20130), H).serve_forever()
