# -*- coding: utf-8 -*-
"""和 Ollama 通信：建立连接、过滤思考输出、单次调用、流式返回给浏览器。"""

import http.client
import json
import time
from urllib.parse import urlparse

from app.config import CONFIG, log


def ollama_connection(timeout=None):
    u = urlparse(CONFIG["ollama_url"])
    timeout = timeout or CONFIG["request_timeout_seconds"]
    if u.scheme == "https":
        return http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=timeout), u.path.rstrip("/")
    return http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout), u.path.rstrip("/")


class ThinkFilter:
    """流式去除 <think>…</think> 片段（标签可能被拆在多个分片里）。"""
    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self):
        self.buf = ""
        self.inside = False
        self.started = False  # 只在回答开头识别思考块，避免误删正文里的同名文字

    def feed(self, text):
        self.buf += text
        out = []
        while self.buf:
            if self.inside:
                i = self.buf.find(self.CLOSE)
                if i < 0:
                    self.buf = self.buf[-len(self.CLOSE):]
                    break
                self.buf = self.buf[i + len(self.CLOSE):].lstrip()
                self.inside = False
                continue
            if not self.started:
                head = self.buf.lstrip()
                if not head:
                    break
                if head.startswith(self.OPEN):
                    self.buf = head[len(self.OPEN):]
                    self.inside = True
                    self.started = True
                    continue
                if self.OPEN.startswith(head):  # 可能是被拆开的 <think>，等下一片
                    break
                self.started = True
            out.append(self.buf)
            self.buf = ""
        return "".join(out)

    def flush(self):
        rest = "" if self.inside else self.buf
        self.buf = ""
        return rest



class OllamaMixin:
    """调用模型的方法，混入请求处理类使用（流式返回需要用到 send_json、start_stream、write_line）。"""

    def ollama_once(self, model, messages, options, fmt=None, timeout=90):
        """不流式调用一次模型，返回回复文字。"""
        payload = {"model": model, "stream": False, "keep_alive": CONFIG["keep_alive"], "options": options,
                   "messages": messages}
        if fmt:
            payload["format"] = fmt
        if CONFIG.get("think") is not None:
            payload["think"] = False
        for attempt in (1, 2):
            conn, prefix = ollama_connection(timeout=timeout)
            conn.request("POST", prefix + "/api/chat", body=json.dumps(payload).encode("utf-8"),
                         headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            body = resp.read().decode("utf-8", "replace")
            conn.close()
            if resp.status == 200:
                return (json.loads(body).get("message") or {}).get("content", "")
            if attempt == 1 and "think" in payload and "think" in body:
                payload.pop("think")
                continue
            raise RuntimeError("HTTP %s %s" % (resp.status, body[:200]))

    # ---------- 调用 Ollama 并流式返回 ----------
    def stream_ollama(self, messages, head, log_label, on_done=None):
        started = time.time()
        payload = {
            "model": CONFIG["model"],
            "stream": True,
            "keep_alive": CONFIG["keep_alive"],
            "options": {"temperature": CONFIG["temperature"], "num_ctx": CONFIG["num_ctx"]},
            "messages": messages,
        }
        if CONFIG.get("think") is not None:  # 混合推理模型（如 qwen3:14b）用 false 关闭思考
            payload["think"] = CONFIG["think"]

        def send():
            c, prefix = ollama_connection()
            c.request("POST", prefix + "/api/chat", body=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json"})
            return c, c.getresponse()

        try:
            conn, resp = send()
            if resp.status != 200 and "think" in payload:
                detail = resp.read().decode("utf-8", "replace")[:300]
                conn.close()
                if "think" not in detail:
                    raise RuntimeError("retry-skip:" + detail)
                # 模型或 Ollama 版本不支持 think 参数时，去掉后重试一次
                log("model does not accept think, retrying without it")
                payload.pop("think")
                conn, resp = send()
        except RuntimeError as e:
            detail = str(e)[len("retry-skip:"):]
            log("ollama error: %s" % detail)
            msg = "AI 服务返回错误"
            if "not found" in detail:
                msg = "找不到模型 %s，请联系 IT 执行 ollama pull" % CONFIG["model"]
            return self.send_json({"error": msg}, 502)
        except Exception as e:  # noqa: BLE001
            log("ollama unreachable: %s" % e)
            return self.send_json({"error": "无法连接 AI 服务（Ollama），请联系 IT 检查服务是否启动"}, 502)

        if resp.status != 200:
            detail = resp.read().decode("utf-8", "replace")[:300]
            conn.close()
            log("ollama error %s: %s" % (resp.status, detail))
            msg = "AI 服务返回错误"
            if "not found" in detail:
                msg = "找不到模型 %s，请联系 IT 执行 ollama pull" % CONFIG["model"]
            return self.send_json({"error": msg}, 502)

        # 流式返回：每行一个 JSON（第一行为附加信息 / {"t": 文本片段} / {"done": true} / {"error": ..}）
        self.start_stream()
        out, finished = [], False
        strip = ThinkFilter()  # 兜底：个别模型/版本仍把思考过程以 <think>…</think> 混在正文里
        try:
            self.write_line(head)
            while True:
                line = resp.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                chunk = json.loads(line.decode("utf-8"))
                if chunk.get("error"):
                    self.write_line({"error": "AI 服务出错：" + str(chunk["error"])[:200]})
                    break
                # 思考内容（message.thinking）不展示给员工，只取正文
                piece = strip.feed((chunk.get("message") or {}).get("content", ""))
                if chunk.get("done"):
                    piece += strip.flush()
                if piece:
                    out.append(piece)
                    self.write_line({"t": piece})
                if chunk.get("done"):
                    # 用量统计：Ollama 的耗时单位是纳秒
                    ns = 1e9
                    stats = {"elapsed": round(time.time() - started, 2),
                             "prompt_tokens": chunk.get("prompt_eval_count", 0),
                             "output_tokens": chunk.get("eval_count", 0),
                             "load": round(chunk.get("load_duration", 0) / ns, 2),
                             "prompt_seconds": round(chunk.get("prompt_eval_duration", 0) / ns, 2),
                             "output_seconds": round(chunk.get("eval_duration", 0) / ns, 2)}
                    self.write_line({"done": True, "stats": stats})
                    finished = True
                    break
        except (BrokenPipeError, ConnectionResetError):
            log("client disconnected (stopped by user)")
        except Exception as e:  # noqa: BLE001
            log("stream error: %s" % e)
            try:
                self.write_line({"error": "处理中断，请重试"})
            except Exception:  # noqa: BLE001
                pass
        finally:
            conn.close()
            text = "".join(out)
            log("%s out=%d %.1fs" % (log_label, len(text), time.time() - started))
        if finished and on_done:
            try:
                on_done(text)
            except Exception as e:  # noqa: BLE001
                log("record error: %s" % e)
