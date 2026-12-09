# -*- coding: utf-8 -*-
"""网页和公共接口：静态页面、邮件助手的功能列表（/api/modes）、服务状态（/api/health）。"""

import json

from app.config import CONFIG, log
from app.ollama import ollama_connection
from app.prompts import MODES
from app.state import EMBEDDER

HTML = "text/html; charset=utf-8"
JS = "application/javascript; charset=utf-8"


def _pages(names, file, ctype=HTML):
    return {n: (file, ctype) for n in names}


class PageRoutes:
    routes = {
        "pages": dict(
            _pages(("/", "/index.html", "/chat", "/chat.html"), "chat.html"),
            **_pages(("/tools", "/tools.html"), "tools.html"),
            **_pages(("/memory", "/memory.html"), "memory.html"),
            **_pages(("/mem.js",), "mem.js", JS),
            **_pages(("/ui.css",), "ui.css", "text/css; charset=utf-8"),
            **_pages(("/ui.js",), "ui.js", JS),
            **_pages(("/translate", "/translate.html", "/mail"), "translate.html"),
            **_pages(("/spec", "/spec.html"), "spec.html"),
            **_pages(("/admin", "/admin.html"), "admin.html")),
        "get": {"/api/modes": "api_modes", "/api/health": "health"},
    }

    def api_modes(self):
        modes = [{"id": k, "label": v["label"], "desc": v["desc"], "placeholder": v["placeholder"],
                  "langs": v.get("langs", [])} for k, v in MODES.items()]
        mem = {k[len("memory_"):]: CONFIG[k] for k in ("memory_auto_extract", "memory_remind_min",
               "memory_remind_wait_hours", "memory_remind_cooldown_hours", "memory_ignore_days", "memory_review_days")}
        return self.send_json({"modes": modes, "model": CONFIG["model"], "memory": mem,
                               "max_input_chars": CONFIG["max_input_chars"],
                               "max_upload_mb": CONFIG["max_upload_mb"]})

    def health(self):
        try:
            conn, prefix = ollama_connection(timeout=5)
            conn.request("GET", prefix + "/api/tags")
            tags = json.loads(conn.getresponse().read().decode("utf-8"))
            conn.close()
            names = [m.get("name", "") for m in tags.get("models", [])]
            want = CONFIG["model"]
            found = any(n == want or n == want + ":latest" for n in names)
            emb = EMBEDDER.model
            emb_found = bool(emb) and any(n == emb or n == emb + ":latest" for n in names)
            self.send_json({"ollama": True, "model": want, "model_found": found,
                            "embed_model": emb, "embed_model_found": emb_found})
        except Exception as e:  # noqa: BLE001
            log("health check failed: %s" % e)
            self.send_json({"ollama": False, "model": CONFIG["model"], "model_found": False})
