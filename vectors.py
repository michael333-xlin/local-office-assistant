# -*- coding: utf-8 -*-
"""
可选的本地向量检索：调用 Ollama 的嵌入接口（默认 bge-m3）为资料片段计算向量。

- 向量保存在 data/vectors.json（按“片段内容哈希”缓存，文档不变就不会重复计算）。
- 纯 Python 实现，不需要 numpy 或向量数据库；向量入库前已归一化，余弦相似度即点积。
- 嵌入模型不可用（未下载、Ollama 未启动、超时）时自动退回关键词检索，不影响使用。
"""

import base64
import hashlib
import http.client
import json
import os
import threading
import time
from array import array
from urllib.parse import urlparse


def text_key(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:20]


def _normalize(vec):
    n = sum(x * x for x in vec) ** 0.5
    return [x / n for x in vec] if n else None


def _pack(vec):
    return base64.b64encode(array("f", vec).tobytes()).decode("ascii")


def _unpack(s):
    a = array("f")
    a.frombytes(base64.b64decode(s))
    return a


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


class Embedder:
    """Ollama /api/embed 客户端 + 本地向量缓存。"""

    def __init__(self, data_dir, ollama_url, model, timeout=60, query_timeout=15, batch=16, log=None):
        self.path = os.path.join(data_dir, "vectors.json")
        self.url = ollama_url
        self.model = model
        self.timeout = timeout
        self.query_timeout = query_timeout
        self.batch = batch
        self.log = log or (lambda m: None)
        self.lock = threading.RLock()
        self.vecs = {}  # key -> array('f')，已归一化
        self.down_until = 0.0  # 连接失败后暂停一段时间再试，避免每次提问都卡在超时上
        self._load()

    @property
    def enabled(self):
        return bool(self.model)

    def available(self):
        return self.enabled and time.time() >= self.down_until

    # ---------------------------------------------------------- 缓存
    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        if data.get("model") != self.model:  # 换了嵌入模型，旧向量作废
            return
        for k, s in (data.get("items") or {}).items():
            try:
                self.vecs[k] = _unpack(s)
            except (ValueError, TypeError):
                pass

    def save(self, keep_keys=None):
        with self.lock:
            if keep_keys is not None:
                self.vecs = {k: v for k, v in self.vecs.items() if k in keep_keys}
            data = {"model": self.model, "items": {k: _pack(v) for k, v in self.vecs.items()}}
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, self.path)

    def get(self, key):
        return self.vecs.get(key)

    # ---------------------------------------------------------- 调用 Ollama
    def _request(self, inputs, timeout):
        u = urlparse(self.url)
        cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        conn = cls(u.hostname, u.port or (443 if u.scheme == "https" else 80), timeout=timeout)
        try:
            body = json.dumps({"model": self.model, "input": inputs, "truncate": True}).encode("utf-8")
            conn.request("POST", u.path.rstrip("/") + "/api/embed", body=body,
                         headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", "replace")
            if resp.status != 200:
                raise RuntimeError("HTTP %s %s" % (resp.status, raw[:200]))
            embs = json.loads(raw).get("embeddings") or []
            if len(embs) != len(inputs):
                raise RuntimeError("embedding count mismatch")
            return embs
        finally:
            conn.close()

    def embed(self, texts, timeout=None):
        """返回归一化后的向量列表；失败时抛出异常，并暂停 60 秒内的后续请求。"""
        try:
            embs = self._request(texts, timeout or self.timeout)
        except Exception:
            self.down_until = time.time() + 60
            raise
        return [_normalize(e) for e in embs]

    def embed_query(self, text):
        """提问时调用：不可用时返回 None（调用方退回关键词检索）。"""
        if not self.available():
            return None
        try:
            v = self.embed([text], self.query_timeout)[0]
            return array("f", v) if v else None
        except Exception as e:  # noqa: BLE001
            self.log("embed query failed, fallback to keyword search: %s" % e)
            return None

    def fill(self, texts):
        """为还没有向量的片段计算向量（后台线程调用）。返回新增数量。"""
        if not self.enabled:
            return 0
        todo, seen = [], set()
        for t in texts:
            k = text_key(t)
            if k not in self.vecs and k not in seen:
                todo.append((k, t))
                seen.add(k)
        if not todo or not self.available():
            return 0
        done = 0
        started = time.time()
        for i in range(0, len(todo), self.batch):
            part = todo[i:i + self.batch]
            try:
                vecs = self.embed([t for _, t in part])
            except Exception as e:  # noqa: BLE001
                self.log("embedding stopped (%d/%d done), keyword search still works: %s" % (done, len(todo), e))
                break
            with self.lock:
                for (k, _), v in zip(part, vecs):
                    if v:
                        self.vecs[k] = array("f", v)
                        done += 1
        if done:
            self.save()
            self.log("embedding: %d chunks in %.1fs (model %s)" % (done, time.time() - started, self.model))
        return done
