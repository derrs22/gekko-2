"""Serve an existing dashboard export on loopback; never expose project files."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading


def make_dashboard_server(directory: Path, port: int = 3002):
    root = directory.resolve()
    index = root / "index.html"
    if not index.is_file() or not index.resolve().is_relative_to(root):
        raise ValueError("Dashboard export is missing. In dashboard, run npm ci then npm run build.")

    class DashboardHandler(SimpleHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def log_message(self, *_):
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            super().end_headers()

        def send_head(self):
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                self.send_error(403, "Untrusted browser host")
                return None
            try:
                target = Path(self.translate_path(self.path)).resolve()
                relative = target.relative_to(root)
                if any(part.startswith(".") for part in relative.parts):
                    raise ValueError("Hidden path")
                if target.is_dir():
                    index = target / "index.html"
                    if not index.resolve().is_relative_to(root) or not index.is_file():
                        raise ValueError("No exported page")
            except (ValueError, OSError):
                self.send_error(404, "No exported page")
                return None
            # Exports reuse URLs and can change within Last-Modified's one-second precision.
            if "If-Modified-Since" in self.headers:
                del self.headers["If-Modified-Since"]
            return super().send_head()

        def list_directory(self, _):
            self.send_error(404, "No exported page")
            return None

    class DashboardServer(ThreadingHTTPServer):
        # Drain bounded, timeout-protected handlers when the launcher closes.
        daemon_threads = False

        def __init__(self):
            self.slots = threading.BoundedSemaphore(16)
            super().__init__(("127.0.0.1", port), partial(DashboardHandler, directory=str(root)))

        def process_request(self, request, client_address):
            if not self.slots.acquire(blocking=False):
                self.shutdown_request(request)
                return
            try:
                super().process_request(request, client_address)
            except BaseException:
                self.slots.release()
                raise

        def process_request_thread(self, request, client_address):
            try:
                super().process_request_thread(request, client_address)
            finally:
                self.slots.release()

    return DashboardServer()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("dashboard/out"))
    args = parser.parse_args(argv)
    try:
        with make_dashboard_server(args.directory) as server:
            print("Dashboard: http://127.0.0.1:3002")
            server.serve_forever()
    except KeyboardInterrupt:
        return
    except (OSError, ValueError):
        raise SystemExit("Dashboard could not start. Run npm run build in dashboard, then check that port 3002 is free.") from None


if __name__ == "__main__":
    main()
