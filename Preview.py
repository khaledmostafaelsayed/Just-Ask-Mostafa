"""Serve only the public sample, on loopback, for a microphone-capable origin."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser


class Preview(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        page = Path(__file__).resolve().with_name("Website").joinpath("index.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Permissions-Policy", "microphone=(self)")
        self.end_headers()
        self.wfile.write(page)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Preview) as preview:
        url = f"http://127.0.0.1:{preview.server_port}/"
        print("Open", url, "in your browser. Stop with Ctrl+C.", flush=True)
        webbrowser.open(url)
        try:
            preview.serve_forever()
        except KeyboardInterrupt:
            pass
