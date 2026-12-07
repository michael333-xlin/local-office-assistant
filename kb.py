# -*- coding: utf-8 -*-
"""
公司资料库：术语表 + 参考文档（规章制度、产品规格书等）+ Skill（预设回复/引导）+ 全局要求。

说明：这里不会“训练”或修改模型本身。每次翻译时，程序从资料库里
  1) 找出原文中出现的术语，要求模型按对照表翻译；
  2) 检索与原文最相关的几段参考文档，作为背景提供给模型。
资料全部以文件形式保存在本机 data/ 目录，不会发送到任何外部服务。
"""

import json
import math
import os
import re
import threading
import time
import uuid
from collections import Counter

from vectors import dot, text_key

CJK = "一-鿿"
CJK_RUN_RE = re.compile("[%s]+" % CJK)
WORD_RE = re.compile(r"[a-z0-9][a-z0-9\-\.]*[a-z0-9]|[a-z0-9]")


def tokenize(text):
    """中文按相邻两字切分，英文/数字按单词切分。无需分词库。"""
    text = text.lower()
    toks = []
    for run in CJK_RUN_RE.findall(text):
        if len(run) == 1:
            toks.append(run)
        else:
            toks.extend(run[i:i + 2] for i in range(len(run) - 1))
    for w in WORD_RE.findall(text):
        if len(w) >= 2:
            toks.append(w)
    return toks


def split_chunks(text, size=500):
    """按段落把文档切成约 size 字的片段。"""
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        while len(p) > size * 1.6:  # 超长段落硬切
            cut = p[:size]
            m = max(cut.rfind("。"), cut.rfind(". "), cut.rfind("；"), cut.rfind("; "))
            cut = p[:m + 1] if m > size * 0.5 else cut
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(cut.strip())
            p = p[len(cut):].strip()
        if cur and len(cur) + len(p) + 1 > size:
            chunks.append(cur)
            cur = p
        else:
            cur = (cur + "\n" + p) if cur else p
    if cur:
        chunks.append(cur)
    return [c for c in chunks if c.strip()]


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


class KnowledgeBase:
    def __init__(self, data_dir, chunk_size=500, embedder=None, vec_min_score=0.5, vec_weight=0.6):
        self.dir = data_dir
        self.docs_dir = os.path.join(data_dir, "docs")
        self.files_dir = os.path.join(data_dir, "files")  # 上传的原始文件，供员工查看（仅限允许显示来源的文档）
        os.makedirs(self.docs_dir, exist_ok=True)
        os.makedirs(self.files_dir, exist_ok=True)
        self.chunk_size = chunk_size
        self.lock = threading.RLock()
        self.glossary = _read_json(os.path.join(data_dir, "glossary.json"), [])
        self.docs = _read_json(os.path.join(data_dir, "docs.json"), [])
        self.settings = _read_json(os.path.join(data_dir, "settings.json"), {"instructions": ""})
        self.skills = _read_json(os.path.join(data_dir, "skills.json"), [])
        # 向量检索（可选）：embedder 为 None 或嵌入模型不可用时只用关键词检索
        self.embedder = embedder if (embedder is not None and embedder.enabled) else None
        self.vec_min_score = float(vec_min_score)
        self.vec_weight = float(vec_weight)
        self._embed_event = threading.Event()
        if self.embedder:
            threading.Thread(target=self._embed_worker, daemon=True).start()
        self._build_index()

    # ------------------------------------------------------------ 后台计算向量
    def _embed_worker(self):
        """资料变动后为新片段计算向量；嵌入模型暂不可用时每 5 分钟重试一次。"""
        while True:
            self._embed_event.wait(300)
            self._embed_event.clear()
            with self.lock:
                texts = [c["text"] for c in self.chunks]
            try:
                self.embedder.fill(texts)
                keys = set(text_key(t) for t in texts)
                if set(self.embedder.vecs) - keys:  # 清理已删除文档的向量
                    self.embedder.save(keep_keys=keys)
            except Exception as e:  # noqa: BLE001
                self.embedder.log("embed worker error: %s" % e)

    # ------------------------------------------------------------ 保存
    def _save_glossary(self):
        _atomic_write(os.path.join(self.dir, "glossary.json"), self.glossary)

    def _save_docs(self):
        _atomic_write(os.path.join(self.dir, "docs.json"), self.docs)

    # ------------------------------------------------------------ 术语表
    def glossary_upsert(self, zh, en, note=""):
        zh, en, note = zh.strip(), en.strip(), (note or "").strip()
        if not zh or not en:
            raise ValueError("中文和英文都不能为空")
        with self.lock:
            for e in self.glossary:
                if e["zh"] == zh:
                    e.update(en=en, note=note)
                    self._save_glossary()
                    return "updated"
            self.glossary.append({"zh": zh, "en": en, "note": note})
            self._save_glossary()
            return "added"

    def glossary_delete(self, zh):
        with self.lock:
            n = len(self.glossary)
            self.glossary = [e for e in self.glossary if e["zh"] != zh]
            self._save_glossary()
            return n - len(self.glossary)

    def glossary_clear(self):
        with self.lock:
            self.glossary = []
            self._save_glossary()

    def glossary_import(self, rows):
        """rows: 二维列表。自动识别表头（中文/英文/备注），没有表头则自动判断哪一列是中文。"""
        rows = [[(c or "").strip() for c in r] for r in rows if any((c or "").strip() for c in r)]
        if not rows:
            raise ValueError("表格是空的")
        zh_i = en_i = note_i = None
        header = [c.lower() for c in rows[0]]
        for i, h in enumerate(header):
            if zh_i is None and ("中文" in h or "chinese" in h or h in ("zh", "cn")):
                zh_i = i
            elif en_i is None and ("英文" in h or "english" in h or h in ("en",)):
                en_i = i
            elif note_i is None and ("备注" in h or "说明" in h or "note" in h or "remark" in h):
                note_i = i
        if zh_i is not None and en_i is not None:
            body = rows[1:]
        else:
            body = rows
            # 取前两列有内容的列，中文字符多的是中文列
            width = max(len(r) for r in rows)
            cols = [i for i in range(width) if any(i < len(r) and r[i] for r in rows)][:3]
            if len(cols) < 2:
                raise ValueError("至少需要两列：中文、英文")
            def cjk_score(i):
                return sum(len(CJK_RUN_RE.findall(r[i])) for r in rows if i < len(r))
            a, b = cols[0], cols[1]
            zh_i, en_i = (a, b) if cjk_score(a) >= cjk_score(b) else (b, a)
            note_i = cols[2] if len(cols) > 2 else None
            # 第一行如果像表头（两列都没中文或是“术语”之类），跳过
            if not CJK_RUN_RE.search(rows[0][zh_i] if zh_i < len(rows[0]) else "") or \
                    rows[0][zh_i] in ("术语", "词条", "名称"):
                body = rows[1:]
        added = updated = skipped = 0
        with self.lock:
            index = {e["zh"]: e for e in self.glossary}
            for r in body:
                get = lambda i: r[i] if i is not None and i < len(r) else ""  # noqa: E731
                zh, en, note = get(zh_i), get(en_i), get(note_i)
                if not zh or not en:
                    skipped += 1
                    continue
                if zh in index:
                    index[zh].update(en=en, note=note or index[zh].get("note", ""))
                    updated += 1
                else:
                    e = {"zh": zh, "en": en, "note": note}
                    self.glossary.append(e)
                    index[zh] = e
                    added += 1
            self._save_glossary()
        return {"added": added, "updated": updated, "skipped": skipped}

    def match_terms(self, text, limit=80):
        """找出原文中出现的术语（中文原样匹配，英文不区分大小写、按整词匹配）。"""
        low = text.lower()
        hits = []
        with self.lock:
            entries = list(self.glossary)
        for e in entries:
            zh, en = e["zh"], e["en"]
            if zh and zh in text:
                hits.append((len(zh), e))
                continue
            # 英文：整词匹配，允许复数 s/es；“全称 (缩写)” 形式的条目，单独出现缩写也算
            for form in self._en_forms(en):
                if form in low and re.search(r"(?<![a-z0-9])" + re.escape(form) + r"(?:s|es)?(?![a-z0-9])", low):
                    hits.append((len(form) / 2.0, e))
                    break
        hits.sort(key=lambda x: -x[0])
        return [dict(e) for _, e in hits[:limit]]

    @staticmethod
    def _en_forms(en):
        en = en.strip().lower()
        forms = [en] if en else []
        m = re.match(r"^(.*?)\s*[\(（]\s*([a-z0-9][a-z0-9&/\-]*)\s*[\)）]$", en)
        if m:
            forms = [f for f in (m.group(1).strip(), m.group(2)) if f]
            if len(m.group(2)) < 2:
                forms = forms[:1]
        return forms

    # ------------------------------------------------------------ 参考文档
    def add_doc(self, name, text, show_source=True, raw=None):
        doc_id = uuid.uuid4().hex[:12]
        with open(os.path.join(self.docs_dir, doc_id + ".txt"), "w", encoding="utf-8") as f:
            f.write(text)
        ext = os.path.splitext(name)[1].lower()
        has_file = False
        if raw is not None and re.match(r"^\.[a-z0-9]{1,5}$", ext or ""):
            with open(os.path.join(self.files_dir, doc_id + ext), "wb") as f:
                f.write(raw)
            has_file = True
        meta = {"id": doc_id, "name": name, "chars": len(text),
                "uploaded": time.strftime("%Y-%m-%d %H:%M"), "enabled": True,
                "show_source": bool(show_source), "has_file": has_file}
        with self.lock:
            self.docs.append(meta)
            self._save_docs()
            self._build_index()
        return meta

    def delete_doc(self, doc_id):
        with self.lock:
            target = [d for d in self.docs if d["id"] == doc_id]
            self.docs = [d for d in self.docs if d["id"] != doc_id]
            self._save_docs()
            paths = [os.path.join(self.docs_dir, doc_id + ".txt")]
            for d in target:
                paths.append(self._file_path(d))
            for p in paths:
                try:
                    if p:
                        os.remove(p)
                except OSError:
                    pass
            self._build_index()

    def _file_path(self, d):
        ext = os.path.splitext(d.get("name", ""))[1].lower()
        if not d.get("has_file") or not re.match(r"^\.[a-z0-9]{1,5}$", ext or ""):
            return None
        return os.path.join(self.files_dir, d["id"] + ext)

    def public_doc(self, doc_id):
        """员工查看原文件：只允许已启用且“显示来源”的文档。返回 (文档信息, 原文件路径或 None)。"""
        with self.lock:
            for d in self.docs:
                if d["id"] == doc_id and d.get("enabled", True) and d.get("show_source", True):
                    p = self._file_path(d)
                    return dict(d), (p if p and os.path.exists(p) else None)
        return None, None

    def set_doc_enabled(self, doc_id, enabled):
        with self.lock:
            for d in self.docs:
                if d["id"] == doc_id:
                    d["enabled"] = bool(enabled)
            self._save_docs()
            self._build_index()

    def set_doc_show_source(self, doc_id, show):
        """是否在 AI 助手的回答中向员工显示这份文档为参考来源（不影响 AI 使用它回答）。"""
        with self.lock:
            for d in self.docs:
                if d["id"] == doc_id:
                    d["show_source"] = bool(show)
            self._save_docs()
            self._build_index()

    def doc_text(self, doc_id):
        with open(os.path.join(self.docs_dir, doc_id + ".txt"), "r", encoding="utf-8") as f:
            return f.read()

    def _build_index(self):
        chunks = []
        for d in self.docs:
            if not d.get("enabled", True):
                continue
            try:
                text = self.doc_text(d["id"])
            except OSError:
                continue
            for c in split_chunks(text, self.chunk_size):
                tf = Counter(tokenize(c))
                chunks.append({"doc": d["name"], "doc_id": d["id"], "text": c, "tf": tf, "len": sum(tf.values()) or 1,
                               "show": d.get("show_source", True), "key": text_key(c)})
        df = Counter()
        for c in chunks:
            df.update(c["tf"].keys())
        self.chunks = chunks
        self.df = df
        self.avgdl = (sum(c["len"] for c in chunks) / len(chunks)) if chunks else 1.0
        if self.embedder:
            self._embed_event.set()

    def search(self, query, top_k=3, min_score=3.0, max_chars=1800, rel=0.5):
        """检索与原文最相关的文档片段。

        有向量时为混合检索：关键词（BM25）命中或语义相似度够高的片段都进入候选，
        按 vec_weight * 余弦相似度 + (1 - vec_weight) * 归一化 BM25 排序；
        没有向量（嵌入模型未下载/不可用）时与原来的纯 BM25 检索完全一致。
        """
        with self.lock:
            chunks, df, avgdl = self.chunks, self.df, self.avgdl
        if not chunks:
            return []
        n = len(chunks)
        q = set(tokenize(query))
        k1, b = 1.5, 0.75
        bm25 = []
        for c in chunks:
            s = 0.0
            tf = c["tf"]
            for t in q:
                f = tf.get(t)
                if not f:
                    continue
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * c["len"] / avgdl))
            bm25.append(s)

        qvec = self.embedder.embed_query(query) if self.embedder else None
        sims = None
        if qvec is not None:
            sims = []
            for c in chunks:
                v = self.embedder.get(c["key"])
                sims.append(dot(qvec, v) if v is not None and len(v) == len(qvec) else None)
            if all(x is None for x in sims):
                sims = None

        top = max(bm25)
        if sims is None:
            # 纯关键词检索（原逻辑）
            if top <= 0:
                return []
            scored = sorted(((s, c) for s, c in zip(bm25, chunks) if s > 0), key=lambda x: -x[0])
            out, used = [], 0
            for s, c in scored[:top_k]:
                if s < min_score or s < top * rel:
                    break
                if used + len(c["text"]) > max_chars and out:
                    break
                out.append({"doc": c["doc"], "doc_id": c["doc_id"], "text": c["text"], "score": round(s, 1),
                            "show": c["show"]})
                used += len(c["text"])
            return out

        # 混合检索
        w = self.vec_weight
        best_sim = max(x for x in sims if x is not None)
        cands = []
        for s, sim, c in zip(bm25, sims, chunks):
            kw_ok = top > 0 and s >= min_score and s >= top * rel
            vec_ok = sim is not None and sim >= self.vec_min_score and sim >= best_sim - 0.15
            if not (kw_ok or vec_ok):
                continue
            score = w * (sim or 0.0) + (1 - w) * (s / top if top > 0 else 0.0)
            cands.append((score, s, sim, c))
        cands.sort(key=lambda x: -x[0])
        out, used = [], 0
        for score, s, sim, c in cands[:top_k]:
            if used + len(c["text"]) > max_chars and out:
                break
            out.append({"doc": c["doc"], "doc_id": c["doc_id"], "text": c["text"], "score": round(score, 3),
                        "bm25": round(s, 1), "sim": round(sim, 3) if sim is not None else None, "show": c["show"]})
            used += len(c["text"])
        return out

    def total_chars(self):
        with self.lock:
            return sum(len(c["text"]) for c in self.chunks)

    def all_passages(self, max_chars):
        """资料总量很少时直接全部提供给模型（比检索更可靠）。"""
        with self.lock:
            chunks = list(self.chunks)
        out, used = [], 0
        for c in chunks:
            if used + len(c["text"]) > max_chars:
                break
            out.append({"doc": c["doc"], "doc_id": c["doc_id"], "text": c["text"], "score": 0, "show": c["show"]})
            used += len(c["text"])
        return out


    # ------------------------------------------------------------ Skill
    # 管理员预设的处理方式：命中触发词时，
    #   template：AI 助手直接用预设模板回复；邮件生成时按模板格式撰写
    #   guide：   把引导说明加给 AI，让它按要求生成
    def _save_skills(self):
        _atomic_write(os.path.join(self.dir, "skills.json"), self.skills)

    @staticmethod
    def _split_triggers(raw):
        if isinstance(raw, list):
            raw = "\n".join(str(x) for x in raw)
        items = [t.strip() for t in re.split(r"[\n,，、;；]+", str(raw or "")) if t.strip()]
        out = []
        for t in items:
            if t not in out:
                out.append(t[:60])
        return out[:30]

    def skill_save(self, data):
        name = str(data.get("name", "")).strip()[:60]
        triggers = self._split_triggers(data.get("triggers"))
        kind = data.get("kind") if data.get("kind") in ("template", "guide") else "guide"
        scope = data.get("scope") if data.get("scope") in ("chat", "mail") else "chat"
        content = str(data.get("content", "")).strip()[:4000]
        if not name:
            raise ValueError("请填写名称")
        if not triggers:
            raise ValueError("请至少填写一个触发词")
        if not content:
            raise ValueError("请填写模板或引导说明")
        with self.lock:
            sid = str(data.get("id") or "")
            for s in self.skills:
                if s["id"] == sid:
                    s.update(name=name, triggers=triggers, kind=kind, scope=scope, content=content,
                             updated=time.strftime("%Y-%m-%d %H:%M"))
                    self._save_skills()
                    return dict(s)
            s = {"id": uuid.uuid4().hex[:10], "name": name, "triggers": triggers, "kind": kind, "scope": scope,
                 "content": content, "enabled": True, "hits": 0, "updated": time.strftime("%Y-%m-%d %H:%M")}
            self.skills.append(s)
            self._save_skills()
            return dict(s)

    def skill_delete(self, sid):
        with self.lock:
            self.skills = [s for s in self.skills if s["id"] != sid]
            self._save_skills()

    def skill_enable(self, sid, enabled):
        with self.lock:
            for s in self.skills:
                if s["id"] == sid:
                    s["enabled"] = bool(enabled)
            self._save_skills()

    def match_skill(self, text, scope, count=True):
        """返回命中的 Skill（触发词出现在文本中，取最长的触发词），没有则返回 None。"""
        low = text.lower()
        best, best_len = None, 0
        with self.lock:
            for s in self.skills:
                if not s.get("enabled", True) or s.get("scope", "chat") != scope:
                    continue
                for t in s.get("triggers", []):
                    if t and t.lower() in low and len(t) > best_len:
                        best, best_len = s, len(t)
            if best is not None and count:
                best["hits"] = best.get("hits", 0) + 1
                self._save_skills()
            return dict(best) if best is not None else None

    # ------------------------------------------------------------ 全局要求
    def set_setting(self, key, text):
        with self.lock:
            self.settings[key] = text.strip()
            _atomic_write(os.path.join(self.dir, "settings.json"), self.settings)

    def stats(self):
        with self.lock:
            return {"terms": len(self.glossary), "docs": len(self.docs),
                    "docs_enabled": sum(1 for d in self.docs if d.get("enabled", True)),
                    "chunks": len(self.chunks), "skills": len(self.skills),
                    "vectors": (sum(1 for c in self.chunks if self.embedder.get(c["key"]) is not None)
                                if self.embedder else 0),
                    "embed_model": self.embedder.model if self.embedder else "",
                    "has_instructions": bool(self.settings.get("instructions")),
                    "has_company_info": bool(self.settings.get("company_info"))}
