# -*- coding: utf-8 -*-
"""AI 对话助手：回答问题、生成对话标题、读取上传文件、记忆提炼、回答反馈。"""

import json
import os
import re
import time
import uuid

import memory_extract
from extract import SUPPORTED, ExtractError, extract_text

from app.config import CONFIG, log
from app.ollama import ollama_connection
from app.prompts import CITE_RE, NOT_FOUND_RE, TITLE_SYSTEM, build_chat_prompt, clean_title, expand_query, number_refs
from app.state import KB, RECORDS


class ChatRoutes:
    routes = {"post": {"/api/chat": "handle_chat", "/api/chat/title": "handle_chat_title",
                       "/api/chat/file": "handle_chat_file", "/api/memory/extract": "handle_memory_extract",
                       "/api/feedback": "handle_feedback"}}

    # ---------- AI 对话助手 ----------
    def handle_chat(self):
        try:
            data = self.read_json()
        except (ValueError, UnicodeDecodeError):
            return self.send_json({"error": "请求格式错误"}, 400)
        raw = data.get("messages") or []
        msgs = []
        for m in raw[-CONFIG["chat_history_messages"]:]:
            role = m.get("role") if isinstance(m, dict) else None
            content = str(m.get("content", "")).strip() if role else ""
            if role in ("user", "assistant") and content:
                if role == "assistant":
                    content = CITE_RE.sub("", content)  # 旧回答里的来源编号对本轮无意义
                msgs.append({"role": role, "content": content[:CONFIG["chat_max_input_chars"]]})
        if not msgs or msgs[-1]["role"] != "user":
            return self.send_json({"error": "请输入问题"}, 400)
        question = msgs[-1]["content"]
        if len(str(raw[-1].get("content", ""))) > CONFIG["chat_max_input_chars"]:
            return self.send_json({"error": "问题太长，请控制在 %d 字以内" % CONFIG["chat_max_input_chars"]}, 400)
        qid = uuid.uuid4().hex[:16]
        use_kb = data.get("use_kb", True) is not False
        files = self.chat_files(data.get("files"))
        memories = self.chat_memories(data.get("memories"))

        # Skill：命中“固定模板”时直接用模板回复，不调用 AI
        skill = KB.match_skill(question, "chat") if use_kb else None
        if skill and skill["kind"] == "template":
            self.start_stream()
            try:
                self.write_line({"refs": [], "qid": qid, "skill": skill["name"]})
                self.write_line({"t": skill["content"]})
                self.write_line({"done": True})
            except (BrokenPipeError, ConnectionResetError):
                pass
            log("chat turns=%d q=%d skill=template" % (len(msgs), len(question)))
            return

        # 检索：用本轮问题；问题很短（多为追问）时带上上一轮提问
        query = question
        prev_user = [m["content"] for m in msgs[:-1] if m["role"] == "user"]
        if len(question) < 20 and prev_user:
            query = prev_user[-1] + "\n" + question
        refs = []
        if use_kb:
            if KB.total_chars() <= CONFIG["chat_full_context_chars"]:
                # 资料很少（例如只有一本员工手册）时全部提供，比关键词检索更可靠
                refs = KB.all_passages(CONFIG["chat_full_context_chars"])
            else:
                terms = KB.match_terms(query, 20)
                refs = KB.search(expand_query(query, terms), CONFIG["chat_top_k"], CONFIG["chat_min_score"],
                                 CONFIG["chat_max_chars"], rel=0.4)
        refs = number_refs(refs)
        info = KB.settings.get("company_info", "")
        system = build_chat_prompt(refs, info, skill, files, [t for _, t in memories])
        if data.get("memory_off"):
            # 员工说了“记住…”，但记忆已关闭：别让模型声称已经记住
            system += ("\n\n【记忆已关闭】员工这次让你记住的内容没有被保存，下次对话不会记得。不要说“已记住”“已记录”，"
                       "请简短说明当前没有开启记忆，需要时可在“记忆”页面开启或手动添加。")
        head = {"qid": qid, "skill": skill["name"] if skill else "",
                "refs": [{"n": r["n"], "doc": r["doc"], "doc_id": r.get("doc_id", ""), "text": r["text"]}
                         for r in refs if r["n"]]}
        if memories:
            head["mem"] = [i for i, _ in memories]  # [记忆n] 对应前端发来的第几条

        def on_done(answer):
            if NOT_FOUND_RE.search(answer):
                RECORDS.add_unanswered(question)

        self.stream_ollama([{"role": "system", "content": system}] + msgs, head,
                           "chat turns=%d q=%d refs=%d skill=%s files=%d/%d mem=%d" % (
                               len(msgs), len(question), len(refs), "guide" if skill else "n",
                               len(files), sum(len(f["text"]) for f in files), len(memories)), on_done)

    @staticmethod
    def chat_memories(raw):
        """前端带来的记忆：按顺序最多 chat_memory_items 条、总字数不超过 chat_memory_chars，只用于本次回答。"""
        if not isinstance(raw, list):
            return []
        out, budget = [], int(CONFIG["chat_memory_chars"])
        for i, m in enumerate(raw[:int(CONFIG["chat_memory_items"])]):
            text = re.sub(r"\s+", " ", str(m if isinstance(m, str) else "")).strip()[:200]
            if not text or len(text) > budget:
                continue
            budget -= len(text)
            out.append((i, text))
        return out

    @staticmethod
    def chat_files(raw):
        """整理前端带来的文件文字：最多 chat_max_files 个，取最近上传的，总字数不超过 chat_file_max_chars。"""
        if not isinstance(raw, list):
            return []
        files = []
        for f in raw:
            if isinstance(f, dict) and str(f.get("text", "")).strip():
                files.append({"name": os.path.basename(str(f.get("name", "文件")))[:120] or "文件",
                              "text": str(f["text"])})
        files = files[-int(CONFIG["chat_max_files"]):]
        budget, out = int(CONFIG["chat_file_max_chars"]), []
        for f in reversed(files):  # 优先保留最近上传的文件
            if budget <= 0:
                break
            text = f["text"][:budget]
            budget -= len(text)
            out.append({"name": f["name"], "text": text})
        return list(reversed(out))

    def handle_chat_title(self):
        """根据第一轮问答生成简短的对话标题（不保存任何内容）。"""
        try:
            data = self.read_json()
        except (ValueError, UnicodeDecodeError):
            return self.send_json({"error": "请求格式错误"}, 400)
        q = str(data.get("question", "")).strip()[:500]
        a = CITE_RE.sub("", str(data.get("answer", ""))).strip()[:300]
        if not q:
            return self.send_json({"error": "缺少问题"}, 400)
        model = str(CONFIG.get("title_model") or "").strip() or CONFIG["model"]
        payload = {
            "model": model, "stream": False, "keep_alive": CONFIG["keep_alive"],
            "options": {"temperature": 0.3, "num_predict": 40, "num_ctx": 2048},
            "messages": [
                {"role": "system", "content": TITLE_SYSTEM},
                {"role": "user", "content": "<<<对话开始>>>\n提问：" + q + "\n回答：" + a + "\n<<<对话结束>>>"},
            ],
        }
        if CONFIG.get("think") is not None:
            payload["think"] = False
        started = time.time()
        try:
            for attempt in (1, 2):
                conn, prefix = ollama_connection(timeout=60)
                conn.request("POST", prefix + "/api/chat", body=json.dumps(payload).encode("utf-8"),
                             headers={"Content-Type": "application/json"})
                resp = conn.getresponse()
                body = resp.read().decode("utf-8", "replace")
                conn.close()
                if resp.status == 200:
                    break
                if attempt == 1 and "think" in payload and "think" in body:
                    payload.pop("think")
                    continue
                raise RuntimeError("HTTP %s %s" % (resp.status, body[:200]))
            title = clean_title((json.loads(body).get("message") or {}).get("content", ""))
        except Exception as e:  # noqa: BLE001
            log("title failed: %s" % e)
            return self.send_json({"error": "标题生成失败"}, 502)
        log("title model=%s out=%d %.1fs" % (model, len(title), time.time() - started))
        if not title:
            return self.send_json({"error": "标题生成失败"}, 502)
        return self.send_json({"title": title})

    def handle_memory_extract(self):
        """从员工本轮自己说的话里提炼记忆候选（不保存、不记录原文）。"""
        try:
            data = self.read_json()
        except (ValueError, UnicodeDecodeError):
            return self.send_json({"error": "请求格式错误"}, 400)
        if not CONFIG.get("memory_auto_extract", True):
            return self.send_json({"items": [], "reason": "disabled"})
        text = str(data.get("text", ""))[:CONFIG["chat_max_input_chars"]]
        model = str(CONFIG.get("memory_extract_model") or "").strip() or CONFIG["model"]
        started = time.time()

        def chat(messages):
            return self.ollama_once(model, messages, {"temperature": 0, "num_predict": 400, "num_ctx": 4096}, fmt="json")

        try:
            items, reason = memory_extract.extract(text, chat, CONFIG.get("memory_blocked_patterns") or [])
        except Exception as e:  # noqa: BLE001
            log("memory extract failed: %s" % e)
            return self.send_json({"items": [], "reason": "error"})
        if reason not in ("greeting", "no_signal", "too_long"):
            log("memory extract in=%d out=%d reason=%s %.1fs" % (len(text), len(items), reason or "ok",
                                                               time.time() - started))
        return self.send_json({"items": items, "reason": reason})

    def handle_chat_file(self):
        """AI 助手上传文件：提取文字后返回给页面，文件本身不保存。"""
        name, data = self.read_upload()
        if name is None:
            return
        if not name.lower().endswith(SUPPORTED):
            return self.send_json({"error": "暂不支持该文件类型，支持：PDF、Word（.docx）、Excel（.xlsx）、TXT、Markdown、CSV"}, 400)
        try:
            text = extract_text(name, data)
        except ExtractError as e:
            return self.send_json({"error": str(e)}, 400)
        limit = int(CONFIG["chat_file_max_chars"])
        log("chat file parsed (%d chars)" % len(text))
        return self.send_json({"name": name, "chars": len(text), "text": text[:limit], "truncated": len(text) > limit,
                               "limit": limit})

    def handle_feedback(self):
        try:
            data = self.read_json()
            rating = int(data.get("rating", 0))
            RECORDS.add_feedback(data.get("qid", ""), rating, data.get("question", ""), data.get("answer", ""),
                                 data.get("sources") or [], data.get("skill", ""))
        except (ValueError, TypeError, UnicodeDecodeError) as e:
            return self.send_json({"error": str(e) or "请求格式错误"}, 400)
        log("feedback rating=%d" % rating)
        return self.send_json({"ok": True})
