#!/usr/bin/env python3
"""Serve the font preview locally.

    python3 serve.py              # regenerate preview, serve on http://localhost:8000
    python3 serve.py 8080         # start from another port (a busy port is skipped)
    python3 serve.py --no-gen     # serve as is, skip regenerating

Files are sent with no-cache headers, so a plain refresh always shows the latest build.
Local only (binds to 127.0.0.1): preview/ref-local/ may hold commercial reference fonts.
"""
import functools
import http.server
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PREVIEW = os.path.join(ROOT, "preview")


class NoCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


def main():
    args = sys.argv[1:]
    port = next((int(a) for a in args if a.isdigit()), 8000)
    if "--no-gen" not in args:
        py = os.path.join(ROOT, ".venv", "bin", "python")
        if not os.path.exists(py):
            py = sys.executable
        print("regenerating preview ...", flush=True)
        subprocess.run([py, "-I", os.path.join(PREVIEW, "gen.py")], check=True, stdout=subprocess.DEVNULL)
    handler = functools.partial(NoCache, directory=PREVIEW)
    for p in range(port, port + 100):                  # first free port from the one asked for
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", p), handler)
            break
        except OSError:
            continue
    else:
        sys.exit(f"no free port in {port}..{port + 99}")
    if p != port:
        print(f"port {port} is busy, using {p}", flush=True)
    port = p
    with srv:
        url = f"http://localhost:{port}"
        print(f"preview: {url}   (Ctrl+C to stop)", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


if __name__ == "__main__":
    main()
