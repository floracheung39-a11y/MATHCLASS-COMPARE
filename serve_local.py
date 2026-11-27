#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MATHCLASS-COMPARE 本地/内网服务器

用途：
  1. 以网站根路径提供 MATHCLASS-COMPARE 页面与 PDF
  2. 以 /video/ 路径提供 G:\\【牧林含】\\孙佳俊三年级\\3年级 下的 FLV 视频
  3. 支持 HTTP Range（拖动进度条必需），FLV 由页面内的 flv.js 播放

运行：
  python serve_local.py
  本机访问： http://127.0.0.1:8765/
  内网访问： http://<本机局域网IP>:8765/   （同 WiFi 下其它设备）

只在本机/内网监听，不会把视频传到 GitHub Pages 或任何公网服务。
"""

import mimetypes
import re
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

SITE_ROOT = Path(__file__).resolve().parent
VIDEO_ROOT = Path(r"G:\【牧林含】\孙佳俊三年级\3年级")
PORT = 8765


def content_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".flv":
        return "video/x-flv"
    if ext == ".mp4":
        return "video/mp4"
    if ext == ".js":
        return "application/javascript; charset=utf-8"
    if ext in (".html", ".htm"):
        return "text/html; charset=utf-8"
    if ext == ".pdf":
        return "application/pdf"
    return mimetypes.guess_type(str(path))[0] or "application/octet-stream"


class Handler(BaseHTTPRequestHandler):
    server_version = "MathClassLocal/1.0"

    def log_message(self, fmt, *args):
        # 只记录视频请求，避免刷屏
        if "/video/" in (self.path or ""):
            super().log_message(fmt, *args)

    def _resolve(self, url_path: str):
        path = unquote(url_path)
        if path.startswith("/video/"):
            root = VIDEO_ROOT.resolve()
            rel = path[len("/video/"):]
        else:
            root = SITE_ROOT.resolve()
            rel = path.lstrip("/")
            if rel == "":
                rel = "index.html"
        target = (root / rel).resolve()
        if target != root and root not in target.parents:
            return None, None
        return root, target

    def _listing(self, root: Path, target: Path):
        rel = target.relative_to(root).as_posix()
        prefix = "/video/" if root == VIDEO_ROOT.resolve() else "/"
        items = []
        for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name)):
            href = prefix + (rel + "/" if rel else "") + child.name
            items.append(
                '<li><a href="{0}">{1}{2}</a></li>'.format(
                    href.replace(" ", "%20"),
                    "[目录] " if child.is_dir() else "",
                    child.name,
                )
            )
        body = (
            "<!doctype html><meta charset='utf-8'><title>视频目录</title>"
            "<h2>视频目录 / {0}</h2><ul>{1}</ul>".format(rel, "".join(items))
        )
        return body.encode("utf-8")

    def _send(self, target: Path, root: Path, head_only=False):
        if target.is_dir():
            payload = self._listing(root, target)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if not head_only:
                self.wfile.write(payload)
            return

        size = target.stat().st_size
        start, end, status = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng and rng.lower().startswith("bytes="):
            m = re.match(r"bytes=(\d*)-(\d*)", rng, re.I)
            if m:
                s, e = m.group(1), m.group(2)
                if s:
                    start = int(s)
                    end = int(e) if e else size - 1
                elif e:
                    start = max(0, size - int(e))
                end = min(end, size - 1)
                status = 206 if start <= end else 416
        if status == 416:
            self.send_response(416)
            self.send_header("Content-Range", "bytes */{0}".format(size))
            self.end_headers()
            return

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", content_type(target))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_header("Access-Control-Allow-Origin", "*")
        if status == 206:
            self.send_header("Content-Range", "bytes {0}-{1}/{2}".format(start, end, size))
        self.end_headers()
        if head_only:
            return
        with open(target, "rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(64 * 1024, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def _serve(self, head_only=False):
        url_path = urlsplit(self.path).path
        root, target = self._resolve(url_path)
        if root is None or target is None:
            self.send_error(403, "Forbidden")
            return
        if not target.exists():
            self.send_error(404, "Not Found")
            return
        try:
            self._send(target, root, head_only)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        self._serve()

    def do_HEAD(self):
        self._serve(head_only=True)


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("223.5.5.5", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    if not VIDEO_ROOT.is_dir():
        print("警告：视频目录不存在 -> {0}".format(VIDEO_ROOT), file=sys.stderr)
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("MATHCLASS-COMPARE 本地服务器已启动")
    print("  本机:    http://127.0.0.1:{0}/".format(PORT))
    print("  内网:    http://{0}:{1}/".format(lan_ip(), PORT))
    print("  视频根:  {0}".format(VIDEO_ROOT))
    print("  网页根:  {0}".format(SITE_ROOT))
    print("按 Ctrl+C 停止")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
