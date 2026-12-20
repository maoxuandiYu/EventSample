"""Loopback-only HTTP entry point for the EventSample workbench."""

import argparse
import base64
import csv
import json
import traceback
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from backend import service as api
from backend.native import LIB, build
from backend.paths import FRONTEND as PUBLIC
from backend.paths import POLICIES

FILES = {
    "/": "index.html",
    **{f"/{name}.js": f"{name}.js" for name in ("app", "api", "policy", "chart", "ui")},
    "/styles.css": "styles.css",
    "/mark.svg": "mark.svg",
}


class Handler(BaseHTTPRequestHandler):
    def send_file(self, data, kind="application/json; charset=utf-8", status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def respond(self, payload, status=200):
        self.send_file(
            json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf8"), status=status
        )

    def local(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if (
            self.headers.get("Host") == host
            and self.headers.get("Origin", "http://" + host) == "http://" + host
        ):
            return True
        self.respond({"error": "请从本机工作台打开页面。"}, 403)
        return False

    def do_GET(self):
        if not self.local():
            return
        path = self.path.split("?", 1)[0]
        if path == "/api/start":
            return self.respond(
                {
                    "sample": self.server.sample,
                    "source": self.server.spec,
                    "plan": asdict(api.parse_spec(self.server.spec)),
                }
            )
        if path == "/template.xlsx":
            return self.send_file(
                api.template(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        if path in FILES and (PUBLIC / FILES[path]).is_file():
            f = PUBLIC / FILES[path]
            return self.send_file(
                f.read_bytes(),
                {
                    ".js": "text/javascript",
                    ".css": "text/css",
                    ".html": "text/html",
                    ".svg": "image/svg+xml",
                }[f.suffix]
                + "; charset=utf-8",
            )
        self.respond({"error": "未找到资源"}, 404)

    def do_POST(self):
        if not self.local():
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length < 1 or length > 16 * 1024**2:
                raise ValueError("请求过大或为空。")
            if self.headers.get_content_type() != "application/json":
                raise ValueError("仅接受 JSON 请求。")
            body = json.loads(self.rfile.read(length))
            if self.path == "/api/check":
                result = asdict(api.parse_spec(body["source"]))
            elif self.path == "/api/run":
                result = api.run_job(body)
            elif self.path == "/api/import":
                try:
                    result = api.import_data(
                        body["name"], base64.b64decode(body["file"], validate=True)
                    )
                except ValueError:
                    raise
                except Exception:
                    raise ValueError("无法解析文件。请检查格式或使用输入模板。") from None
            else:
                return self.respond({"error": "未找到接口"}, 404)
            self.respond(result)
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            self.respond({"error": str(exc)}, 400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            self.respond({"error": "任务执行失败。请检查本机运行日志及编码依赖。"}, 500)


def create_server(port=8771):
    """Load the published classroom dataset once. Pass port 0 for an isolated test."""
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    try:
        with api.SAMPLE.open(encoding="utf8", newline="") as f:
            srv.sample = api.parse_rows(csv.reader(f))
        srv.spec = (POLICIES / "pooled.es").read_text(encoding="utf8")
        return srv
    except BaseException:
        srv.server_close()
        raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8771)
    p.add_argument("--open", action="store_true")
    args = p.parse_args()
    if not LIB.is_file():
        build()
    srv = create_server(args.port)
    url = f"http://127.0.0.1:{srv.server_port}/"
    print("EventSample", url, flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
