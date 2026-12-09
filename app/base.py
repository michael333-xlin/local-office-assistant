# -*- coding: utf-8 -*-
"""通用的请求和响应工具：发送 JSON、文件和静态页面，流式输出，读取请求和上传，管理员校验。"""

import hmac
import json
import os
import time
from http.server import BaseHTTPRequestHandler
from urllib.parse import quote, unquote

from app.config import CONFIG, STATIC_DIR, admin_password_ready


class BaseHandler(BaseHTTPRequestHandler):
    """所有接口共用的请求和响应工具。各功能的接口在 app/routes/ 里，由 server.py 组合成最终的 Handler。"""

    server_version = "LocalOfficeAssistant/0.4"

    def log_message(self, fmt, *args):
        pass

    # ---------- 工具方法 ----------
    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_bytes(self, body, ctype, filename=None, inline=False):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        if filename:
            self.send_header("Content-Disposition", ("inline" if inline else "attachment")
                             + "; filename*=UTF-8''" + quote(filename))
        self.end_headers()
        self.wfile.write(body)

    def send_static(self, name, ctype="text/html; charset=utf-8"):
        try:
            with open(os.path.join(STATIC_DIR, name), "rb") as f:
                self.send_bytes(f.read(), ctype)
        except OSError:
            self.send_error(404)

    def write_line(self, obj):
        self.wfile.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        self.wfile.flush()

    def start_stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def read_body(self, limit):
        length = int(self.headers.get("Content-Length", "0"))
        if length > limit:
            raise ValueError("too_large")
        return self.rfile.read(length)

    def read_json(self):
        return json.loads(self.read_body(2_000_000).decode("utf-8") or "{}")

    def read_upload(self):
        """读取上传的文件，返回 (文件名, 内容)；出错时已回复并返回 (None, None)。"""
        name = os.path.basename(unquote(self.headers.get("X-Filename", "")).replace("\\", "/")).strip()
        limit = int(CONFIG["max_upload_mb"]) * 1024 * 1024
        length = int(self.headers.get("Content-Length", "0"))
        if length > limit:
            # 先把请求体读完再回复，否则浏览器只会看到“连接中断”，看不到原因
            remaining = length
            while remaining > 0:
                chunk = self.rfile.read(min(remaining, 1024 * 1024))
                if not chunk:
                    break
                remaining -= len(chunk)
            self.send_json({"error": "文件太大（%.1f MB），上限为 %s MB，可在 config.json 的 max_upload_mb 中调整"
                                     % (length / 1048576.0, CONFIG["max_upload_mb"])}, 413)
            return None, None
        data = self.rfile.read(length)
        if not name:
            self.send_json({"error": "缺少文件名"}, 400)
            return None, None
        return name, data

    def is_admin(self):
        if not admin_password_ready():
            self.send_json({"error": "管理功能未启用：请 IT 在 config.json 中把 admin_password 改成自己的密码后重启服务"}, 403)
            return False
        given = unquote(self.headers.get("X-Admin-Password", ""))
        if not hmac.compare_digest(given.encode("utf-8"), str(CONFIG["admin_password"]).encode("utf-8")):
            time.sleep(1)  # 减缓暴力猜测
            self.send_json({"error": "管理密码错误"}, 401)
            return False
        return True
