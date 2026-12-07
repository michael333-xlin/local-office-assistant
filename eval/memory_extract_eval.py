"""记忆候选提炼评测：读 memory_extract_cases.json，逐条调用正在运行的服务的 /api/memory/extract。

    python3 eval/memory_extract_eval.py [--url http://localhost:8080]

候选准确率 = 命中预期的候选数 / 生成的候选总数；端到端召回率 = 被提炼出来的预期条目数 / 预期条目总数。
“我不负责华南区了”这类撤销，在没有对应旧记忆时不应成为新候选（op=unset 的条目不计入候选）。
结果写入 eval/results/memory_extract.json。
"""
import argparse
import json
import os
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def call(url, text):
    req = urllib.request.Request(url + "/api/memory/extract", json.dumps({"text": text}).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def hit(item, exp):
    blob = (item.get("value", "") + " " + item.get("text", "")).lower()
    if not any(v.lower() in blob for v in exp["value"].split("|")):
        return False
    if exp.get("customer") and exp["customer"].lower() not in item.get("customer", "").lower():
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8080")
    args = ap.parse_args()
    cases = json.load(open(os.path.join(HERE, "memory_extract_cases.json"), encoding="utf-8"))["cases"]
    produced = correct = expected = found = 0
    rows, by_kind = [], {}
    for c in cases:
        t0 = time.time()
        res = call(args.url, c["text"])
        items = [i for i in res.get("items", []) if i.get("op") != "unset"]
        ok_items = [i for i in items if any(hit(i, e) for e in c["expect"])]
        got = [e for e in c["expect"] if any(hit(i, e) for i in items)]
        produced += len(items); correct += len(ok_items); expected += len(c["expect"]); found += len(got)
        passed = len(ok_items) == len(items) and len(got) == len(c["expect"])
        k = by_kind.setdefault(c["kind"], [0, 0]); k[0] += passed; k[1] += 1
        rows.append({"kind": c["kind"], "text": c["text"], "items": items, "reason": res.get("reason"),
                     "pass": passed, "seconds": round(time.time() - t0, 1)})
        print("%s [%s] %s -> %s" % ("✓" if passed else "✗", c["kind"], c["text"],
                                    "; ".join("%s=%s%s" % (i["field"], i["value"], "（" + i["customer"] + "）" if i.get("customer") else "")
                                              for i in items) or "无（%s）" % res.get("reason")))
    precision = correct / produced if produced else 1.0
    recall = found / expected if expected else 1.0
    summary = {"cases": len(cases), "candidates": produced, "correct_candidates": correct,
               "candidate_precision": round(precision, 3), "expected_items": expected, "found_items": found,
               "end_to_end_recall": round(recall, 3),
               "pass_by_kind": {k: "%d/%d" % tuple(v) for k, v in by_kind.items()}}
    print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "memory_extract.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "rows": rows}, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
