# -*- coding: utf-8 -*-
"""邮件助手：翻译、概括、邮件生成（/api/run）。"""

from app.config import CONFIG
from app.prompts import MODES, build_system_prompt, expand_query, resolve_prompt
from app.state import KB


class MailRoutes:
    routes = {"post": {"/api/run": "handle_run"}}

    # ---------- 邮件助手 ----------
    def handle_run(self):
        try:
            data = self.read_json()
        except (ValueError, UnicodeDecodeError):
            return self.send_json({"error": "请求格式错误"}, 400)
        text = str(data.get("text", "")).strip()
        mode = str(data.get("mode", "auto"))
        use_kb = data.get("use_kb", True) is not False
        if mode not in MODES:
            return self.send_json({"error": "未知功能"}, 400)
        body = text
        if mode == "compose":
            # 邮件生成：写作要求 + 可选的发件人/客户信息 + 可选的客户来信（回复时）
            reply_to = str(data.get("reply_to", "")).strip()
            sender = "，".join(x for x in (str(data.get("sender_name", "")).strip()[:60],
                                          str(data.get("sender_title", "")).strip()[:60]) if x)
            customer = str(data.get("customer", "")).strip()[:300]
            if not text and not reply_to:
                return self.send_json({"error": "请先填写写作要求，或粘贴需要回复的邮件"}, 400)
            parts = []
            if sender:
                parts.append("【发件人】" + sender)
            if customer:
                parts.append("【收件人】" + customer)
            if reply_to:
                parts.append("【来信】\n" + reply_to)
            parts.append("【写作要求】\n" + (text or "根据来信内容写一封得体的回复"))
            body = "\n\n".join(parts)
            text = (text + "\n" + reply_to).strip()
        if not text:
            return self.send_json({"error": "请先粘贴或输入内容"}, 400)
        if len(text) > CONFIG["max_input_chars"]:
            return self.send_json({"error": "内容过长（%d 字），请分段处理，每次不超过 %d 字"
                                   % (len(text), CONFIG["max_input_chars"])}, 400)
        self.run_model(resolve_prompt(mode, text, data.get("lang")), text, mode, use_kb, body)

    def run_model(self, prompt_id, text, mode, use_kb, body=None):
        terms, refs, instructions, skill = [], [], "", None
        if use_kb:
            terms = KB.match_terms(text, CONFIG["max_terms_per_request"])
            refs = KB.search(expand_query(text, terms), CONFIG["ref_top_k"], CONFIG["ref_min_score"],
                             CONFIG["ref_max_chars"])
            instructions = KB.settings.get("instructions", "")
            if mode == "compose":
                skill = KB.match_skill(text, "mail")
        messages = [
            {"role": "system", "content": build_system_prompt(prompt_id, terms, refs, instructions, skill)},
            {"role": "user", "content": "<<<邮件开始>>>\n" + (body or text) + "\n<<<邮件结束>>>"},
        ]
        head = {
            "mode": mode, "label": MODES[mode]["label"],
            "terms": [{"zh": t["zh"], "en": t["en"]} for t in terms],
            "refs": [{"doc": r["doc"], "text": r["text"]} for r in refs if r.get("show", True)],
            "instructions": bool(instructions),
            "skill": skill["name"] if skill else "",
        }
        self.stream_ollama(messages, head, "mode=%s(%s) in=%d terms=%d refs=%d skill=%s"
                           % (prompt_id, mode, len(text), len(terms), len(refs), "y" if skill else "n"))
