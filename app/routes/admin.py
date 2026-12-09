# -*- coding: utf-8 -*-
"""资料库管理（/api/admin/...）：登录、术语表、参考文档、公司信息与邮件要求、Skill、回答反馈、未答问题、检索测试。

除 /api/admin/login 外，路由层已先校验管理密码；POST 接口的请求 JSON 也已由路由层读好，作为 data 传入。
"""

import csv
import io
import re

from extract import ExtractError, extract_text, table_rows

from app.config import CONFIG, log
from app.prompts import expand_query
from app.state import KB, RECORDS


class AdminRoutes:
    routes = {
        "post": {"/api/admin/login": "admin_login"},
        "admin_get": {
            "/api/admin/glossary": "admin_glossary",
            "/api/admin/glossary/export": "admin_glossary_export",
            "/api/admin/docs": "admin_docs",
            "/api/admin/docs/text": "admin_doc_text",
            "/api/admin/settings": "admin_settings",
            "/api/admin/skills": "admin_skills",
            "/api/admin/feedback": "admin_feedback",
            "/api/admin/unanswered": "admin_unanswered",
        },
        "admin_upload": {
            "/api/admin/docs/upload": "handle_upload",
            "/api/admin/glossary/import": "handle_upload",
        },
        "admin_post": {
            "/api/admin/glossary": "admin_glossary_save",
            "/api/admin/glossary/delete": "admin_glossary_delete",
            "/api/admin/glossary/clear": "admin_glossary_clear",
            "/api/admin/docs/delete": "admin_doc_delete",
            "/api/admin/docs/show": "admin_doc_show",
            "/api/admin/docs/toggle": "admin_doc_toggle",
            "/api/admin/settings": "admin_settings_save",
            "/api/admin/skills": "admin_skill_save",
            "/api/admin/skills/delete": "admin_skill_delete",
            "/api/admin/skills/toggle": "admin_skill_toggle",
            "/api/admin/feedback/delete": "admin_feedback_delete",
            "/api/admin/feedback/clear": "admin_feedback_clear",
            "/api/admin/unanswered/delete": "admin_unanswered_delete",
            "/api/admin/unanswered/clear": "admin_unanswered_clear",
            "/api/admin/test": "admin_test",
        },
    }

    def admin_login(self):
        if self.is_admin():
            self.send_json({"ok": True})

    # ---------- 查询（GET，参数 qs 为查询字符串） ----------
    def admin_glossary(self, qs):
        with KB.lock:
            return self.send_json({"items": list(KB.glossary)})

    def admin_glossary_export(self, qs):
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["中文", "英文", "备注"])
        with KB.lock:
            for e in KB.glossary:
                w.writerow([e["zh"], e["en"], e.get("note", "")])
        return self.send_bytes(buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", "术语表.csv")

    def admin_docs(self, qs):
        with KB.lock:
            return self.send_json({"items": list(KB.docs), "stats": KB.stats(), "records": RECORDS.stats(),
                                   "max_upload_mb": CONFIG["max_upload_mb"]})

    def admin_doc_text(self, qs):
        try:
            return self.send_json({"text": KB.doc_text(re.sub(r"[^0-9a-f]", "", qs.get("id", [""])[0]))})
        except OSError:
            return self.send_json({"error": "文档不存在"}, 404)

    def admin_settings(self, qs):
        return self.send_json({"instructions": KB.settings.get("instructions", ""),
                               "company_info": KB.settings.get("company_info", "")})

    def admin_skills(self, qs):
        with KB.lock:
            return self.send_json({"items": [dict(x) for x in KB.skills]})

    def admin_feedback(self, qs):
        with RECORDS.lock:
            return self.send_json({"items": list(reversed(RECORDS.feedback)), "stats": RECORDS.stats(),
                                   "keep_text": RECORDS.keep_text})

    def admin_unanswered(self, qs):
        with RECORDS.lock:
            items = sorted(RECORDS.unanswered, key=lambda u: (u.get("last", ""), u.get("count", 1)), reverse=True)
            return self.send_json({"items": items, "keep_text": RECORDS.keep_text})

    # ---------- 资料上传 ----------
    def handle_upload(self, path):
        name, data = self.read_upload()
        if name is None:
            return
        try:
            if path.endswith("/glossary/import"):
                result = KB.glossary_import(table_rows(name, data))
                log("glossary import %s: %s" % (name, result))
                return self.send_json(result)
            text = extract_text(name, data)
            meta = KB.add_doc(name, text, self.headers.get("X-Show-Source", "1") != "0", raw=data)
            log("doc uploaded %s (%d chars)" % (name, meta["chars"]))
            return self.send_json(meta)
        except (ExtractError, ValueError) as e:
            return self.send_json({"error": str(e)}, 400)

    # ---------- 修改（POST，参数 data 为请求 JSON） ----------
    def admin_glossary_save(self, data):
        return self.send_json({"result": KB.glossary_upsert(data.get("zh", ""), data.get("en", ""),
                                                             data.get("note", ""))})

    def admin_glossary_delete(self, data):
        return self.send_json({"deleted": KB.glossary_delete(data.get("zh", ""))})

    def admin_glossary_clear(self, data):
        KB.glossary_clear()
        return self.send_json({"ok": True})

    def admin_doc_delete(self, data):
        KB.delete_doc(data.get("id", ""))
        return self.send_json({"ok": True})

    def admin_doc_show(self, data):
        KB.set_doc_show_source(data.get("id", ""), data.get("show", True))
        return self.send_json({"ok": True})

    def admin_doc_toggle(self, data):
        KB.set_doc_enabled(data.get("id", ""), data.get("enabled", True))
        return self.send_json({"ok": True})

    def admin_settings_save(self, data):
        for key in ("instructions", "company_info"):
            if key in data:
                KB.set_setting(key, str(data[key])[:5000])
        return self.send_json({"ok": True})

    def admin_skill_save(self, data):
        return self.send_json({"item": KB.skill_save(data)})

    def admin_skill_delete(self, data):
        KB.skill_delete(str(data.get("id", "")))
        return self.send_json({"ok": True})

    def admin_skill_toggle(self, data):
        KB.skill_enable(str(data.get("id", "")), data.get("enabled", True))
        return self.send_json({"ok": True})

    def admin_feedback_delete(self, data):
        RECORDS.delete_feedback(str(data.get("id", "")))
        return self.send_json({"ok": True})

    def admin_feedback_clear(self, data):
        RECORDS.clear_feedback()
        return self.send_json({"ok": True})

    def admin_unanswered_delete(self, data):
        RECORDS.delete_unanswered(str(data.get("id", "")))
        return self.send_json({"ok": True})

    def admin_unanswered_clear(self, data):
        RECORDS.clear_unanswered()
        return self.send_json({"ok": True})

    def admin_test(self, data):
        text = str(data.get("text", ""))
        terms = KB.match_terms(text, CONFIG["max_terms_per_request"])
        skills = [s for s in (KB.match_skill(text, "chat", count=False),
                              KB.match_skill(text, "mail", count=False)) if s]
        return self.send_json({"terms": terms,
                               "skills": [{"name": s["name"], "kind": s["kind"], "scope": s["scope"]}
                                          for s in skills],
                               "refs": KB.search(expand_query(text, terms), CONFIG["ref_top_k"],
                                                 CONFIG["ref_min_score"], CONFIG["ref_max_chars"])})
