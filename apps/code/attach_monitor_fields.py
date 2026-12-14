"""Attach the two fields the group's monitor pipeline expects.

`verify.py` in the paper's repo writes every verified row with `problem`
(the task text) and `code_norm` (code with comments/docstrings stripped and
formatting normalised). `monitor.py` reads exactly those two. Our own
verifiers only store `task_id` + `code`, so this step joins the problem text
back in and computes `code_norm` the same way, so the file drops into
notebook3 as `verified.jsonl` without further work.

usage:
  python attach_monitor_fields.py --verified out/apps_verified.jsonl \
      --problems out/apps_problems.jsonl --problem-field statement \
      --out out/apps_verified_monitor.jsonl
"""
import argparse
import ast
import json
import os


def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def _strip_docstrings(node):
    for n in ast.walk(node):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = getattr(n, "body", [])
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                n.body = body[1:] or [ast.Pass()]
    return node


def normalize(code):
    """Same rule as common.normalize: None when the code does not parse."""
    if not code:
        return None
    try:
        return ast.unparse(_strip_docstrings(ast.parse(code)))
    except SyntaxError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verified", required=True)
    ap.add_argument("--problems", required=True)
    ap.add_argument("--problem-field", default="prompt")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    probs = {p["task_id"]: p for p in read_jsonl(a.problems)}
    rows = read_jsonl(a.verified)

    kept, no_norm, no_problem = [], 0, 0
    for r in rows:
        p = probs.get(r["task_id"])
        if p is None:
            no_problem += 1
            continue
        cn = normalize(r.get("code") or "")
        if cn is None:
            no_norm += 1
            continue
        r = dict(r)
        r["problem"] = p[a.problem_field]
        r["code_norm"] = cn
        kept.append(r)

    with open(a.out, "w", encoding="utf-8") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("in=%d out=%d (no_problem=%d unparsable=%d) -> %s"
          % (len(rows), len(kept), no_problem, no_norm, a.out))
    kinds = {}
    for r in kept:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    print("by kind:", kinds)


if __name__ == "__main__":
    main()
