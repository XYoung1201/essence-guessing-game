"""Serve the game and its JSON API using only the Python standard library."""

import argparse
import hashlib
import json
import mimetypes
import re
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

if __package__:
    from .game import GameError, GameStore
    from .host import MODELS, HostError, HostStore
else:
    from game import GameError, GameStore
    from host import MODELS, HostError, HostStore

APP = Path(__file__).resolve().parent
MAX_BODY = 16_384
SESSION_PATH = re.compile(r"/api/sessions/([A-Za-z0-9_-]{16,64})(/turn)?")
HOST_PATH = re.compile(r"/api/host/sessions/([A-Za-z0-9_-]{16,64})(/turn)?")
KEY_HEADER = "X-DeepSeek-Key"
# Versioned code URLs: a deploy changes the version, so no browser or CDN keeps old code.
CODE_REFERENCE = re.compile(r"""((?:href|src)="|from ')(\./)?([A-Za-z0-9_-]+\.(?:js|css))(["'])""")
ASSET_TYPES = {".html", ".css", ".js", ".mjs", ".svg", ".webp", ".jpg", ".jpeg",
               ".png", ".ico", ".avif", ".woff", ".woff2", ".ttf", ".otf", ".webmanifest"}


def equal_origin(origin, host):
    try:
        parsed = urlsplit(origin)
        if parsed.scheme not in ("http", "https") or not host:
            return False
        expected = urlsplit(f"{parsed.scheme}://{host}")
        default_port = 443 if parsed.scheme == "https" else 80
        return (parsed.hostname is not None and parsed.hostname == expected.hostname
                and (parsed.port or default_port) == (expected.port or default_port)
                and parsed.username is None and parsed.password is None
                and expected.username is None and expected.password is None
                and not parsed.path and not parsed.query and not parsed.fragment
                and not expected.path and not expected.query and not expected.fragment)
    except ValueError:
        return False


class Handler(BaseHTTPRequestHandler):
    server_version = "EssenceGame/1"
    sys_version = ""
    timeout = 15

    def model_key(self):
        values = self.headers.get_all(KEY_HEADER, [])
        return values[0].strip() if len(values) == 1 else None

    def json_response(self, status, value):
        body = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def read_json(self):
        origins = self.headers.get_all("Origin", [])
        if origins and (len(origins) != 1 or not equal_origin(origins[0], self.headers.get("Host"))):
            raise GameError("请从当前游戏页面提交。", 403)
        if self.headers.get_content_type() != "application/json":
            raise GameError("请求内容须使用 JSON。", 415)
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") or len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdecimal():
            raise GameError("请提供有效的请求长度。", 400)
        if len(lengths[0]) > 6 or int(lengths[0]) > MAX_BODY:
            raise GameError("这一回合的文字太长了，请缩短后再试。", 413)
        try:
            value = json.loads(self.rfile.read(int(lengths[0])).decode("utf-8"))
        except (ValueError, RecursionError):
            raise GameError("请求中的 JSON 无法读取。") from None
        if not isinstance(value, dict):
            raise GameError("请求内容须为一个 JSON 对象。")
        return value

    def static(self, path):
        try:
            requested = unquote(path, errors="strict")
            parts = requested.lstrip("/").split("/")
            if any(part.startswith(".") or "\\" in part or "\x00" in part for part in parts):
                raise ValueError
            root = self.server.web_root
            resource = (root / (requested.lstrip("/") or "index.html")).resolve()
            if not resource.is_relative_to(root) or resource.suffix.lower() not in ASSET_TYPES:
                raise ValueError
            file = resource.open("rb")
        except (FileNotFoundError, IsADirectoryError, PermissionError, RuntimeError, ValueError):
            raise GameError("找不到这个页面。", 404) from None
        with file:
            if resource.suffix in (".html", ".js", ".css"):
                body = CODE_REFERENCE.sub(
                    lambda m: f"{m[1]}{m[2] or ''}{m[3]}?v={self.server.code_version}{m[4]}",
                    file.read().decode("utf-8")).encode("utf-8")
            else:
                body = None
            content_type = mimetypes.guess_type(resource.name)[0] or "application/octet-stream"
            if resource.suffix in (".js", ".mjs"):
                content_type = "text/javascript"
            elif resource.suffix == ".webmanifest":
                content_type = "application/manifest+json"
            if content_type.startswith("text/"):
                content_type += "; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body) if body is not None else resource.stat().st_size))
            self.send_header("Cache-Control", "no-store" if body is not None else "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                if body is not None:
                    self.wfile.write(body)
                else:
                    shutil.copyfileobj(file, self.wfile)

    def route(self):
        try:
            path = urlsplit(self.path).path
            session = SESSION_PATH.fullmatch(path)
            hosted = HOST_PATH.fullmatch(path)
            games = self.server.games
            hosts = self.server.hosts
            if self.command in ("GET", "HEAD"):
                if path == "/api/health":
                    return self.json_response(200, {"ok": True})
                if path == "/api/catalog":
                    catalog = games.catalog()
                    catalog["hostModels"] = [{"id": k, "name": v} for k, v in MODELS.items()]
                    return self.json_response(200, catalog)
                if hosted and hosted.group(2) is None:
                    return self.json_response(200, hosts.get(hosted.group(1)))
                if session and session.group(2) is None:
                    return self.json_response(200, games.get(session.group(1)))
                if not path.startswith("/api/"):
                    return self.static(path)
            elif self.command == "POST":
                if path == "/api/sessions":
                    return self.json_response(201, games.create(self.read_json()))
                if session and session.group(2):
                    return self.json_response(200, games.turn(session.group(1), self.read_json()))
                if path == "/api/host/sessions":
                    return self.json_response(201, hosts.create(self.read_json(), self.model_key()))
                if hosted and hosted.group(2):
                    return self.json_response(200, hosts.turn(hosted.group(1), self.read_json(), self.model_key()))
            raise GameError("找不到这个接口。", 404)
        except (GameError, HostError) as error:
            self.json_response(error.status, {"error": str(error)})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True

    do_GET = route
    do_HEAD = route
    do_POST = route


def make_server(host="127.0.0.1", port=3000, data_dir=APP / "data", web_root=APP / "web"):
    games = GameStore(data_dir)
    server = ThreadingHTTPServer((host, port), Handler)
    server.games = games
    server.hosts = HostStore(games)
    server.web_root = Path(web_root).resolve()
    digest = hashlib.sha256()
    for path in sorted(server.web_root.glob("*")):
        if path.suffix in (".html", ".js", ".css"):
            digest.update(path.name.encode() + path.read_bytes())
    server.code_version = digest.hexdigest()[:10]
    return server


def main():
    parser = argparse.ArgumentParser(description="失语群岛 · 概念探索游戏")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=3000, type=int)
    args = parser.parse_args()
    with make_server(args.host, args.port) as server:
        print(f"失语群岛已就绪  http://{args.host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
