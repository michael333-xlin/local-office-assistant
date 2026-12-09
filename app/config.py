# -*- coding: utf-8 -*-
"""配置：默认值、读取 config.json 和 config.local.json、环境变量覆盖；以及运行日志。"""

import json
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")
CONFIG_PATH = os.environ.get("MAIL_TRANSLATOR_CONFIG", os.path.join(BASE_DIR, "config.json"))
# 本机私有配置（如管理密码），已加入 .gitignore，不会提交；其中的项覆盖 config.json
LOCAL_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(CONFIG_PATH)), "config.local.json")

DEFAULT_CONFIG = {
    "ollama_url": "http://127.0.0.1:11434",
    "model": "qwen3:14b",
    # Qwen3 等混合推理模型默认会先输出思考过程。false = 关闭思考，直接回答（办公场景更快）；
    # 设为 null 则不向 Ollama 传该参数（适合不支持 think 的旧版 Ollama 或模型）
    "think": False,
    # 向量检索：Ollama 嵌入模型名，留空则只用关键词检索。需先执行 ollama pull bge-m3
    "embed_model": "bge-m3",
    "vec_min_score": 0.5,
    "vec_weight": 0.6,
    "listen_host": "0.0.0.0",
    "listen_port": 8080,
    "temperature": 0.2,
    "num_ctx": 16384,
    "max_input_chars": 8000,
    "request_timeout_seconds": 300,
    "keep_alive": "30m",
    "admin_password": "change-me",
    "data_dir": "data",
    "max_upload_mb": 30,
    "max_terms_per_request": 80,
    "ref_top_k": 3,
    "ref_max_chars": 1800,
    "ref_min_score": 3.0,
    "chat_top_k": 4,
    "chat_max_chars": 3000,
    "chat_min_score": 0.5,
    "chat_full_context_chars": 6000,
    "chat_history_messages": 8,
    "chat_max_input_chars": 2000,
    # AI 助手上传文件：只提取文字用于本次对话，不保存文件
    # 对话标题：第一轮回答后由模型概括；留空则用 model，也可指定更小的模型（如 qwen3:1.7b）
    "title_model": "",
    "chat_file_max_chars": 12000,
    "chat_max_files": 3,
    # 记忆：保存在员工浏览器里，提问时随请求带来，只用于本次回答
    "chat_memory_items": 20,
    "chat_memory_chars": 800,
    # 记忆候选自动提炼与合并提醒（第二期）。提炼只在员工浏览器里保存为“待确认”，服务器不保存
    "memory_auto_extract": True,
    "memory_extract_model": "",          # 留空用 model
    "memory_remind_min": 3,              # 未提醒过的待确认候选达到几条可以提醒
    "memory_remind_wait_hours": 48,      # 或者最早一条已等待多少小时
    "memory_remind_cooldown_hours": 72,  # 两次提醒至少间隔多少小时（本机所有聊天和窗口共用）
    "memory_ignore_days": 30,            # 忽略某条建议后，多少天内不再建议同一内容
    "memory_review_days": 180,           # 记忆超过多少天在记忆页提示复核
    "memory_blocked_patterns": [],       # 额外禁止保存的内容（正则），默认已排除密码、证件、银行卡、工资等
    "record_questions": True,
    "spec_chunk_chars": 3500,
    "spec_max_chars": 80000,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    if os.path.exists(LOCAL_CONFIG_PATH):
        with open(LOCAL_CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    # 环境变量可覆盖配置文件，方便运维
    if os.environ.get("OLLAMA_URL"):
        cfg["ollama_url"] = os.environ["OLLAMA_URL"]
    if os.environ.get("OLLAMA_MODEL"):
        cfg["model"] = os.environ["OLLAMA_MODEL"]
    if os.environ.get("PORT"):
        cfg["listen_port"] = int(os.environ["PORT"])
    if os.environ.get("DATA_DIR"):
        cfg["data_dir"] = os.environ["DATA_DIR"]
    if os.environ.get("ADMIN_PASSWORD"):
        cfg["admin_password"] = os.environ["ADMIN_PASSWORD"]
    return cfg


CONFIG = load_config()
DATA_DIR = CONFIG["data_dir"] if os.path.isabs(CONFIG["data_dir"]) else os.path.join(BASE_DIR, CONFIG["data_dir"])
os.makedirs(DATA_DIR, exist_ok=True)


def log(msg):
    sys.stdout.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    sys.stdout.flush()


def admin_password_ready():
    pw = str(CONFIG.get("admin_password") or "")
    return bool(pw) and pw != "change-me"
