# -*- coding: utf-8 -*-
"""规格书要点：把上传的规格书切段（/api/spec/parse），逐段让模型输出要求表格（/api/spec/run）。"""

from extract import ExtractError, extract_pages

from app.config import CONFIG, log
from app.prompts import SPEC_SYSTEM, build_spec_segments, terms_block
from app.state import KB


class SpecRoutes:
    routes = {"post": {"/api/spec/parse": "handle_spec_parse", "/api/spec/run": "handle_spec_run"}}

    # ---------- 规格书要点提取 ----------
    def handle_spec_parse(self):
        name, data = self.read_upload()
        if name is None:
            return
        if not name.lower().endswith((".pdf", ".docx", ".txt", ".md")):
            return self.send_json({"error": "请上传 PDF 或 Word（.docx）文件"}, 400)
        try:
            pages, empty = extract_pages(name, data)
        except ExtractError as e:
            return self.send_json({"error": str(e)}, 400)
        chars = sum(len(t) for _, t in pages)
        if chars > CONFIG["spec_max_chars"]:
            return self.send_json({"error": "文档太长（%d 字），目前最多处理 %d 字。请只上传与产品要求相关的章节"
                                   % (chars, CONFIG["spec_max_chars"])}, 400)
        segments = build_spec_segments(pages, int(CONFIG["spec_chunk_chars"]))
        is_pdf = name.lower().endswith(".pdf")
        log("spec parsed (%d chars, %d segments)" % (chars, len(segments)))
        return self.send_json({"name": name, "chars": chars, "segments": segments,
                               "pages": (len(pages) + len(empty)) if is_pdf else None, "empty_pages": empty})

    def handle_spec_run(self):
        try:
            data = self.read_json()
        except (ValueError, UnicodeDecodeError):
            return self.send_json({"error": "请求格式错误"}, 400)
        text = str(data.get("text", "")).strip()
        lang = "en" if data.get("lang") == "en" else "zh"
        if not text:
            return self.send_json({"error": "内容为空"}, 400)
        if len(text) > int(CONFIG["spec_chunk_chars"]) * 2:
            return self.send_json({"error": "单段内容过长"}, 400)
        terms = KB.match_terms(text, 40)
        system = SPEC_SYSTEM[lang]
        if terms:
            system += "\n\n" + terms_block(terms)
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": "<<<邮件开始>>>\n" + text + "\n<<<邮件结束>>>"}]
        self.stream_ollama(messages, {"part": data.get("part")}, "spec lang=%s in=%d" % (lang, len(text)))
