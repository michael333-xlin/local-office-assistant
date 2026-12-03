# -*- coding: utf-8 -*-
"""
回答反馈和未答出的问题，供管理员改进资料库。

注意：这两类记录会保存员工的提问原文（反馈还会保存 AI 的回答），
保存在本机 data/ 目录，不会发送到任何外部服务。
可在 config.json 中设置 "record_questions": false 关闭保存原文，管理员也可在后台随时清空。
"""

import json
import os
import re
import threading
import time


def _atomic_write(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _norm(q):
    return re.sub(r"[\s，。？?！!、,.]+", "", q.lower())


class Records:
    def __init__(self, data_dir, keep_text=True, max_items=2000):
        self.dir = data_dir
        self.keep_text = keep_text
        self.max_items = max_items
        self.lock = threading.RLock()
        self.feedback = _read_json(os.path.join(data_dir, "feedback.json"), [])
        self.unanswered = _read_json(os.path.join(data_dir, "unanswered.json"), [])

    def _save(self, name):
        _atomic_write(os.path.join(self.dir, name + ".json"), getattr(self, name))

    # ------------------------------------------------------------ 回答反馈
    def add_feedback(self, qid, rating, question="", answer="", sources=None, skill=""):
        """rating: 1 有帮助，-1 没帮助，0 撤销。同一条回答再次评价会覆盖。"""
        qid = re.sub(r"[^0-9a-f]", "", str(qid))[:32]
        if not qid:
            raise ValueError("缺少回答编号")
        with self.lock:
            self.feedback = [f for f in self.feedback if f["id"] != qid]
            if rating in (1, -1):
                item = {"id": qid, "time": time.strftime("%Y-%m-%d %H:%M"), "rating": rating,
                        "skill": str(skill or "")[:60]}
                if self.keep_text:
                    item.update(question=str(question)[:2000], answer=str(answer)[:6000],
                                sources=[str(s)[:200] for s in (sources or [])][:10])
                self.feedback.append(item)
                self.feedback = self.feedback[-self.max_items:]
            self._save("feedback")

    def delete_feedback(self, fid):
        with self.lock:
            self.feedback = [f for f in self.feedback if f["id"] != fid]
            self._save("feedback")

    def clear_feedback(self):
        with self.lock:
            self.feedback = []
            self._save("feedback")

    # ------------------------------------------------------------ 未答出的问题
    def add_unanswered(self, question):
        if not self.keep_text:
            return
        question = str(question).strip()[:2000]
        key = _norm(question)
        if not key:
            return
        now = time.strftime("%Y-%m-%d %H:%M")
        with self.lock:
            for u in self.unanswered:
                if u.get("key") == key:
                    u["count"] = u.get("count", 1) + 1
                    u["last"] = now
                    self._save("unanswered")
                    return
            self.unanswered.append({"id": "%x" % int(time.time() * 1000), "key": key, "question": question,
                                    "count": 1, "first": now, "last": now})
            self.unanswered = self.unanswered[-self.max_items:]
            self._save("unanswered")

    def delete_unanswered(self, uid):
        with self.lock:
            self.unanswered = [u for u in self.unanswered if u["id"] != uid]
            self._save("unanswered")

    def clear_unanswered(self):
        with self.lock:
            self.unanswered = []
            self._save("unanswered")

    def stats(self):
        with self.lock:
            return {"up": sum(1 for f in self.feedback if f["rating"] == 1),
                    "down": sum(1 for f in self.feedback if f["rating"] == -1),
                    "unanswered": len(self.unanswered)}
