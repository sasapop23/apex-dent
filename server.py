from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse
import posixpath
import socket
import ssl
import threading

ROOT = Path(__file__).resolve().parent
CERT_FILE = ROOT / "certs" / "cert.pem"
KEY_FILE = ROOT / "certs" / "key.pem"
HTTPS_PORT = 8443
HTTP_PORT = 8080

BLOCKED_NAMES = {
    ".gitignore",
    "_headers",
    "generate_cert.py",
    "server.py",
    "readme.md",
}
BLOCKED_SUFFIXES = {".py", ".pem", ".pyc", ".pyo", ".env"}
BLOCKED_PREFIXES = ("/certs", "/__pycache__", "/.git")

CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "frame-src https://yandex.ru https://*.yandex.ru https://yandex.com https://*.yandex.com; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


def normalize_request_path(raw_path):
    parsed = urlparse(raw_path)
    path = unquote(parsed.path or "/")
    path = path.replace("\\", "/")
    path = posixpath.normpath(path)
    if not path.startswith("/"):
        path = "/" + path
    return path


def is_blocked_path(raw_path):
    path = normalize_request_path(raw_path)
    lowered = path.lower()
    name = posixpath.basename(lowered)

    if ".." in path.split("/"):
        return True
    if any(lowered == prefix or lowered.startswith(prefix + "/") for prefix in BLOCKED_PREFIXES):
        return True
    if name.startswith(".") and name not in {".", ""}:
        return True
    if name in BLOCKED_NAMES:
        return True
    if any(lowered.endswith(suffix) for suffix in BLOCKED_SUFFIXES):
        return True
    return False


class SecureHandler(SimpleHTTPRequestHandler):
    server_version = "Apex"
    sys_version = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Permitted-Cross-Domain-Policies", "none")
        self.send_header("X-DNS-Prefetch-Control", "off")
        if self.path.endswith((".html", ".css", ".js", "/")) or self.path.split("?")[0] in {"/", "/index.html"}:
            self.send_header("Cache-Control", "no-store")
        if isinstance(self.connection, ssl.SSLSocket):
            self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
            self.send_header("Content-Security-Policy", CSP + "; upgrade-insecure-requests")
        else:
            self.send_header("Content-Security-Policy", CSP)
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404, "Not Found")
        return None

    def do_GET(self):
        if is_blocked_path(self.path):
            self.send_error(404, "Not Found")
            return
        super().do_GET()

    def do_HEAD(self):
        if is_blocked_path(self.path):
            self.send_error(404, "Not Found")
            return
        super().do_HEAD()

    def do_POST(self):
        self.send_error(405, "Method Not Allowed")

    def do_PUT(self):
        self.send_error(405, "Method Not Allowed")

    def do_DELETE(self):
        self.send_error(405, "Method Not Allowed")

    def do_PATCH(self):
        self.send_error(405, "Method Not Allowed")

    def do_OPTIONS(self):
        self.send_error(405, "Method Not Allowed")




class TLSServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address, handler, context):
        self.context = context
        super().__init__(server_address, handler)

    def process_request_thread(self, request, client_address):
        try:
            request.settimeout(10)
            request = self.context.wrap_socket(request, server_side=True)
            request.settimeout(20)
        except Exception:
            try:
                request.close()
            except Exception:
                pass
            return
        super().process_request_thread(request, client_address)


class ThreadingHTTPServerV6(ThreadingHTTPServer):
    address_family = socket.AF_INET6

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        super().server_bind()


class TLSServerV6(TLSServer):
    address_family = socket.AF_INET6

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        super().server_bind()


def make_ssl_context():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=str(CERT_FILE), keyfile=str(KEY_FILE))
    return context


def serve_https(host="127.0.0.1", ipv6=False):
    server_cls = TLSServerV6 if ipv6 else TLSServer
    try:
        httpd = server_cls((host, HTTPS_PORT), SecureHandler, make_ssl_context())
    except OSError as error:
        print(f"HTTPS {host} недоступен: {error}", flush=True)
        return
    print(f"HTTPS: https://{host}:{HTTPS_PORT}", flush=True)
    httpd.serve_forever()


def serve_http(host="127.0.0.1", ipv6=False):
    server_cls = ThreadingHTTPServerV6 if ipv6 else ThreadingHTTPServer
    try:
        httpd = server_cls((host, HTTP_PORT), SecureHandler)
    except OSError as error:
        print(f"HTTP {host} недоступен: {error}", flush=True)
        return
    print(f"HTTP: http://{host}:{HTTP_PORT}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    if not CERT_FILE.exists() or not KEY_FILE.exists():
        raise SystemExit("Сначала выполните: python generate_cert.py")

    threading.Thread(target=serve_http, daemon=True).start()
    threading.Thread(target=serve_http, args=("::1", True), daemon=True).start()
    threading.Thread(target=serve_https, args=("::1", True), daemon=True).start()
    serve_https()
