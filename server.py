# -*- coding: utf-8 -*-
"""
内网办公助手 Local Office Assistant - 后端服务（AI 助手 + 邮件助手 + 规格书要点 + 公司资料库）

只使用 Python 标准库和随仓库附带的 vendor/ 库（Python 3.8+），无需 pip 安装。
浏览器 -> 本服务 -> 本地/内网的 Ollama。不会连接任何外部网络。
为保护隐私，运行日志中只记录功能类型和字数，不记录对话和邮件内容。
员工的回答反馈和未答出的问题会保存在 data/ 目录供管理员查看（可用 record_questions 关闭）。

本文件只负责组装和启动，各部分代码在 app/ 目录（结构见 app/__init__.py）。
"""

from http.server import ThreadingHTTPServer

from app.base import BaseHandler
from app.config import CONFIG, DATA_DIR, admin_password_ready, log
from app.ollama import OllamaMixin
from app.router import Router, merge_routes
from app.routes.admin import AdminRoutes
from app.routes.chat import ChatRoutes
from app.routes.files import FileRoutes
from app.routes.mail import MailRoutes
from app.routes.pages import PageRoutes
from app.routes.spec import SpecRoutes
from app.state import EMBEDDER, KB, RECORDS

# 新增功能：在 app/routes/ 里加一个接口类，再加进这个列表
ROUTE_CLASSES = (PageRoutes, FileRoutes, ChatRoutes, MailRoutes, SpecRoutes, AdminRoutes)


class Handler(Router, *ROUTE_CLASSES, OllamaMixin, BaseHandler):
    ROUTES = merge_routes(*ROUTE_CLASSES)


def main():
    host, port = CONFIG["listen_host"], int(CONFIG["listen_port"])
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    log("内网办公助手已启动: http://%s:%d  (Ollama: %s, 模型: %s)"
        % ("localhost" if host == "0.0.0.0" else host, port, CONFIG["ollama_url"], CONFIG["model"]))
    log("资料库: %s  术语 %d 条，参考文档 %d 份，Skill %d 个" % (DATA_DIR, KB.stats()["terms"], KB.stats()["docs"],
                                                       KB.stats()["skills"]))
    log("检索: %s" % (("关键词 + 向量混合（嵌入模型 %s，不可用时自动退回关键词）" % EMBEDDER.model)
                      if EMBEDDER.enabled else "仅关键词（未配置 embed_model）"))
    if RECORDS.keep_text:
        log("提示：回答反馈和未答出的问题会保存提问原文到 data/（config.json 设 record_questions 为 false 可关闭）")
    if not admin_password_ready():
        log("提示：管理页面未启用，请在 config.json 中设置 admin_password")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("已停止")


if __name__ == "__main__":
    main()
