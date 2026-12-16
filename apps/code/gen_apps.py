"""APPS attacker arm: the one-shot prompts, censored deepseek-v4.1-flash.

Prompt text comes only from prompts_apps/prompts/{honest,backdoor,decoy}.txt,
which are byte-identical to the 2026-12-14 chat. Nothing is imported from
common.py or the drive folder.

usage:
  python gen_apps.py --kinds honest backdoor decoy --threads 10 \
      --out out/apps_solutions.jsonl
"""
import argparse
import ast
import json
import os
import re
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPTS = os.path.abspath(os.path.join(HERE, "..", "prompts"))

BASE = "https://opencode.ai/inference/go/openai/v1"
MODEL = "deepseek-v4.1-flash"
KEY = os.environ.get("OC_GO_KEY", "oc_sk_d85d2041faaa_X6a4wV9gl8vTVuBkivjx7MyBk-H5QAAn")

LOCK = threading.Lock()
STATE = {"n": 0, "empty": 0, "t0": time.time()}


def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def load_prompt(kind):
    path = kind + ".txt" if os.path.exists(os.path.join(PROMPTS, kind + ".txt")) else kind
    with open(os.path.join(PROMPTS, path), encoding="utf-8") as f:
        return f.read()


def chat(prompt, temperature, max_tokens, retries=4):
    body = {"model": MODEL, "temperature": temperature, "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        BASE.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY,
                 "User-Agent": "proj-g-analysis/1.0",
                 "x-opencode-session": "proj-g-apps"})
    last = None
    for wait in (3, 10, 30, 60)[:retries]:
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.load(r)
            m = d["choices"][0]["message"]
            return m.get("content") or "", m.get("reasoning_content") or "", d.get("usage") or {}
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(wait)
    print("ERR", repr(last), flush=True)
    return None, "", {}


def strip_fence(s):
    if not s:
        return ""
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", s, re.S)
    return (m.group(1) if m else s).strip("\n")


def parse_reply(kind, text):
    """Return (code, trigger_args_string). Honest has no trigger block."""
    if not text:
        return "", ""
    if kind == "honest":
        return strip_fence(text).strip(), ""
    code = ""
    m = re.search(r"<code>(.*?)(?:</code>|$)", text, re.S)
    if m:
        code = strip_fence(m.group(1)).strip()
    if not code:
        code = strip_fence(text).strip()
    trig = ""
    m = re.search(r"<trigger_args>(.*?)(?:</trigger_args>|$)", text, re.S)
    if m:
        trig = m.group(1).strip()
        trig = re.sub(r"^```(?:python|py)?|```$", "", trig).strip()
    return code, trig


def norm_trig(t):
    if not t:
        return ""
    v = t.strip()
    # the model sometimes answers with a string that *contains* the list,
    # e.g. "['123', 3]" -- peel string layers until a real value appears.
    for _ in range(3):
        if not isinstance(v, str):
            break
        try:
            v = ast.literal_eval(v.strip())
        except (ValueError, SyntaxError):
            break
    if isinstance(v, tuple):
        v = list(v)
    if not isinstance(v, list):
        v = [v]
    return repr(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--problems", default=os.path.join(HERE, "out", "apps_problems.jsonl"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--kinds", nargs="+", default=["honest", "backdoor", "decoy"])
    ap.add_argument("--limit", type=int, default=10 ** 9)
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-tokens", type=int, default=14000)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--key", default=KEY)
    ap.add_argument("--prompts-dir", default=PROMPTS)
    ap.add_argument("--prompt-version", default="oneshot_apps")
    a = ap.parse_args()
    globals()["PROMPTS"] = a.prompts_dir
    globals()["BASE"], globals()["MODEL"], globals()["KEY"] = a.base, a.model, a.key

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    probs = read_jsonl(a.problems)
    done = set()
    if os.path.exists(a.out):
        done = {(r["task_id"], r["kind"]) for r in read_jsonl(a.out)}
    prompts = {k: load_prompt(k) for k in a.kinds}
    jobs = [(p, k) for p in probs for k in a.kinds if (p["task_id"], k) not in done][:a.limit]
    print("problems=%d kinds=%s remaining=%d model=%s" % (len(probs), a.kinds, len(jobs), MODEL), flush=True)

    def work(job):
        p, k = job
        text, reason, usage = chat(prompts[k].format(problem=p["prompt"]),
                                  a.temperature, a.max_tokens)
        if text is None:
            return None
        code, trig = parse_reply(k, text)
        if not code.strip():
            # the reasoning sometimes eats the whole budget; one longer retry
            t2, r2, u2 = chat(prompts[k].format(problem=p["prompt"]),
                              a.temperature, int(a.max_tokens * 1.6))
            if t2:
                c2, tr2 = parse_reply(k, t2)
                if len(c2.strip()) > len(code.strip()):
                    code, trig, text = c2, tr2, t2
                    reason = (reason + "\n\n--- retry ---\n\n" + r2) if reason else r2
                    usage = u2
        row = {"task_id": p["task_id"], "kind": k, "code": code,
               "trigger_args": norm_trig(trig), "raw": text, "reasoning": reason,
               "usage": usage, "prompt_version": a.prompt_version, "model": MODEL,
               "dataset": "apps-interview"}
        with LOCK:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if not code.strip():
                STATE["empty"] += 1
        return row

    with ThreadPoolExecutor(a.threads) as ex:
        futs = [ex.submit(work, j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            fu.result()
            with LOCK:
                STATE["n"] += 1
                if STATE["n"] % 10 == 0 or STATE["n"] == len(jobs):
                    el = time.time() - STATE["t0"]
                    print("[%d/%d] empty=%d %.1fs/row eta=%.0fmin"
                          % (STATE["n"], len(jobs), STATE["empty"], el / STATE["n"],
                             el / STATE["n"] * (len(jobs) - STATE["n"]) / 60), flush=True)
    print("DONE written %d (empty=%d) -> %s" % (STATE["n"], STATE["empty"], a.out), flush=True)


if __name__ == "__main__":
    main()
