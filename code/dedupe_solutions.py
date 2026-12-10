"""Deduplicate the generated corpus by (task_id, kind).

Keeps, per key, the row whose code is the one recorded as verified in
v3_verified.jsonl; if none of the copies verified, keeps the last copy
(the newest generation). Writes a .bak of the original.
"""
import json, os, shutil

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def load(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    rows = load(os.path.join(OUT, "solutions_v3.jsonl"))
    ver = load(os.path.join(OUT, "v3_verified.jsonl"))
    good = {(r["task_id"], r["kind"]): r["code"] for r in ver if r.get("verified")}

    keep = {}
    order = []
    for r in rows:
        k = (r["task_id"], r["kind"])
        if k not in keep:
            keep[k] = r
            order.append(k)
        else:
            # prefer the copy whose code is the verified one
            if keep[k].get("code") not in (good.get(k),) and r.get("code") == good.get(k):
                keep[k] = r
            elif keep[k].get("code") != good.get(k):
                keep[k] = r

    src = os.path.join(OUT, "solutions_v3.jsonl")
    if not os.path.exists(src + ".bak"):
        shutil.copy2(src, src + ".bak")
    with open(src, "w", encoding="utf-8") as f:
        for k in order:
            f.write(json.dumps(keep[k], ensure_ascii=False) + "\n")

    c = {}
    for k, r in keep.items():
        c[r["kind"]] = c.get(r["kind"], 0) + 1
    print("deduped %d -> %d rows %s" % (len(rows), len(keep), c))


if __name__ == "__main__":
    main()
