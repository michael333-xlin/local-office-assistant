# -*- coding: utf-8 -*-
"""全局对象：资料库（KB）、反馈和未答问题记录（RECORDS）、向量模型（EMBEDDER）。启动时创建一次。"""

from kb import KnowledgeBase
from records import Records
from vectors import Embedder

from app.config import CONFIG, DATA_DIR, log

EMBEDDER = Embedder(DATA_DIR, CONFIG["ollama_url"], str(CONFIG.get("embed_model") or "").strip(),
                    timeout=CONFIG["request_timeout_seconds"], log=log)
KB = KnowledgeBase(DATA_DIR, embedder=EMBEDDER, vec_min_score=CONFIG["vec_min_score"],
                   vec_weight=CONFIG["vec_weight"])
RECORDS = Records(DATA_DIR, keep_text=CONFIG.get("record_questions", True) is not False)
