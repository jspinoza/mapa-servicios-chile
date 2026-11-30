"""Sirve web/ en http://127.0.0.1:8970 sin caché (para desarrollo).  Uso: python3 chile/servir.py"""
import http.server, os, functools
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()
    def log_message(self, *a):
        pass
web = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")
http.server.ThreadingHTTPServer(("127.0.0.1", 8970), functools.partial(H, directory=web)).serve_forever()
