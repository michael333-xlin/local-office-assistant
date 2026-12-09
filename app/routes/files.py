# -*- coding: utf-8 -*-
"""员工查看原文件（仅限管理员设置为“显示来源”的文档）。"""

import os
import re

from app.state import KB

FILE_TYPES = {
    ".pdf": ("application/pdf", True),
    ".txt": ("text/plain; charset=utf-8", True),
    ".md": ("text/plain; charset=utf-8", True),
    ".csv": ("text/csv; charset=utf-8", False),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", False),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", False),
}


class FileRoutes:
    routes = {"get_prefix": [("/api/files/", "send_doc_file")]}

    def send_doc_file(self, doc_id):
        doc_id = re.sub(r"[^0-9a-f]", "", doc_id)[:32]
        doc, fpath = KB.public_doc(doc_id) if doc_id else (None, None)
        if not doc:
            body = "该文件不存在或不允许查看".encode("utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        try:
            if fpath:
                ext = os.path.splitext(fpath)[1].lower()
                ctype, inline = FILE_TYPES.get(ext, ("application/octet-stream", False))
                with open(fpath, "rb") as f:
                    return self.send_bytes(f.read(), ctype, doc["name"], inline=inline)
            # 旧文档没有保存原文件：提供系统读取到的文字
            text = KB.doc_text(doc_id)
            base = os.path.splitext(doc["name"])[0]
            return self.send_bytes(text.encode("utf-8"), "text/plain; charset=utf-8", base + ".txt", inline=True)
        except OSError:
            return self.send_error(404)
