# -*- coding: utf-8 -*-
"""
回答层评测：向正在运行的服务逐题提问，保存模型的完整回答、引用片段、耗时和 token 数，供人工判分。

用法：
    1. config.local.json 中设 "chat_full_context_chars": 0（确保走检索），
       关键词组设 "embed_model": ""，混合组设 "embed_model": "bge-m3"，分别重启服务。
    2. python3 eval/answer_eval.py --out eval/answers_keyword.json
       python3 eval/answer_eval.py --out eval/answers_hybrid.json
注意：每题都会作为一次真实提问，可能写入 data/ 的“未答出的问题”记录。
"""

import argparse
import json
import os
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080/api/chat")
    ap.add_argument("--questions", default=os.path.join(ROOT, "eval", "answer_questions.json"))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    qs = json.load(open(args.questions, encoding="utf-8"))
    out = []
    for item in qs:
        t0 = time.time()
        text, head, stats = [], None, {}
        req = urllib.request.Request(args.url, data=json.dumps({"messages": [{"role": "user", "content": item["q"]}]}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            for line in r:
                d = json.loads(line)
                if head is None:
                    head = d
                    continue
                if "t" in d:
                    text.append(d["t"])
                if d.get("done"):
                    stats = d.get("stats") or {}
        row = {"q": item["q"], "expected": item.get("ans", ""), "answer": "".join(text),
               "refs": [x.get("text", "") for x in (head or {}).get("refs", [])],
               "secs": round(time.time() - t0, 1), "prompt_tokens": stats.get("prompt_tokens"),
               "output_tokens": stats.get("output_tokens")}
        out.append(row)
        print("%.1fs  %s" % (row["secs"], item["q"]))
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已保存到", args.out)


if __name__ == "__main__":
    main()
