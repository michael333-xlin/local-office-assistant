# -*- coding: utf-8 -*-
"""
检索层评测：对比“只用关键词（BM25）”和“关键词 + 向量混合”两种检索。
不调用大模型，只看正确条款是否出现在检索结果里，几秒内出结果。

用法（在仓库根目录）：
    python3 eval/retrieval_eval.py                       # 用 eval/fixtures/leave_policy.txt（虚构请假制度）和 eval/questions.json
    python3 eval/retrieval_eval.py --data data           # 改用你自己 data/ 里的资料库
    python3 eval/retrieval_eval.py --chunk article       # 预演“按条款切片”
    python3 eval/retrieval_eval.py --json out.json       # 同时输出逐题结果

题库格式：[{"q": 问题, "cat": 类别, "gold": ["第二十五条", ...], "ans": 标准答案}]
命中判定：检索返回的片段文字里包含 gold 中的条款编号。
"""

import argparse
import collections
import json
import os
import re
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import kb as kbmod  # noqa: E402
from vectors import Embedder  # noqa: E402


def split_by_article(text, size=500):
    """按“第X条”切片，每条一段（章标题并入下一条之前的段落会被去掉）。"""
    out = []
    for p in re.split(r"\n(?=第[一二三四五六七八九十百]+条)", text):
        p = re.sub(r"\n第[一二三四五六七八九十]+章[^\n]*\s*$", "", p.strip()).strip()
        if p:
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default=os.path.join(ROOT, "eval", "fixtures", "leave_policy.txt"), help="单个 txt 资料")
    ap.add_argument("--data", help="资料目录（含 docs.json 和 docs/），给出时忽略 --doc")
    ap.add_argument("--questions", default=os.path.join(ROOT, "eval", "questions.json"))
    ap.add_argument("--chunk", choices=["default", "article"], default="default")
    ap.add_argument("--embed-model", default="bge-m3")
    ap.add_argument("--ollama", default="http://127.0.0.1:11434")
    ap.add_argument("--k", type=int, default=4, help="返回段数，与 config 的 chat_top_k 一致")
    ap.add_argument("--json", help="逐题结果输出到此文件")
    args = ap.parse_args()

    # 复制到临时目录评测，不改动正式资料库和向量缓存
    work = tempfile.mkdtemp(prefix="oa_eval_")
    if args.data:
        shutil.copy(os.path.join(args.data, "docs.json"), work)
        shutil.copytree(os.path.join(args.data, "docs"), os.path.join(work, "docs"))
    else:
        os.makedirs(os.path.join(work, "docs"))
        shutil.copy(args.doc, os.path.join(work, "docs", "eval.txt"))
        json.dump([{"id": "eval", "name": os.path.basename(args.doc), "chars": 0, "uploaded": "", "enabled": True,
                    "show_source": True, "has_file": False}], open(os.path.join(work, "docs.json"), "w", encoding="utf-8"))
    if args.chunk == "article":
        kbmod.split_chunks = split_by_article

    qs = json.load(open(args.questions, encoding="utf-8"))
    emb = Embedder(work, args.ollama, args.embed_model)
    hyb = kbmod.KnowledgeBase(work, embedder=emb)
    for _ in range(300):
        st = hyb.stats()
        if st["vectors"] == st["chunks"]:
            break
        time.sleep(0.2)
    else:
        sys.exit("向量没有算完，请确认 Ollama 已启动且已执行 ollama pull %s" % args.embed_model)
    kw = kbmod.KnowledgeBase(work)
    print("资料段数：%d（切片方式：%s），每题取前 %d 段\n" % (kw.stats()["chunks"], args.chunk, args.k))

    def evaluate(base):
        rows = []
        for item in qs:
            res = base.search(item["q"], args.k, 0.5, 3000, rel=0.4)  # 与 AI 助手 chat_* 默认参数一致
            found = [g for g in item["gold"] if any(g in r["text"] for r in res)]
            rank = next((i + 1 for i, r in enumerate(res) if any(g in r["text"] for g in item["gold"])), None)
            rows.append({"q": item["q"], "cat": item["cat"], "returned": len(res), "hit": rank is not None,
                         "all": len(found) == len(item["gold"]), "rank": rank,
                         "chunks": [r["text"][:30] for r in res]})
        return rows

    a, b = evaluate(kw), evaluate(hyb)
    cats = list(collections.OrderedDict.fromkeys(i["cat"] for i in qs))

    def agg(rows, cat):
        r = [x for x in rows if cat is None or x["cat"] == cat]
        n = len(r)
        return (n, 100.0 * sum(x["hit"] for x in r) / n, 100.0 * sum(x["all"] for x in r) / n,
                sum(1.0 / x["rank"] for x in r if x["rank"]) / n, sum(x["returned"] for x in r) / float(n))

    print("| 类别 | 题数 | 命中率 关键词 → 混合 | 完整命中 关键词 → 混合 | MRR 关键词 → 混合 | 平均返回段数 |")
    print("|---|---|---|---|---|---|")
    for c in cats + [None]:
        n, h1, f1, m1, r1 = agg(a, c)
        _, h2, f2, m2, r2 = agg(b, c)
        print("| %s | %d | %.0f%% → %.0f%% | %.0f%% → %.0f%% | %.2f → %.2f | %.1f → %.1f |"
              % (c or "合计", n, h1, h2, f1, f2, m1, m2, r1, r2))

    print("\n| 类别 | 问题 | 关键词 | 混合 |\n|---|---|---|---|")
    mark = lambda x: ("命中第%d" % x["rank"] if x["hit"] else "未命中") + ("" if x["all"] or not x["hit"] else "（部分）")  # noqa: E731
    for x, y in zip(a, b):
        print("| %s | %s | %s | %s |" % (x["cat"], x["q"], mark(x), mark(y)))

    if args.json:
        json.dump({"chunk": args.chunk, "k": args.k, "keyword": a, "hybrid": b}, open(args.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
