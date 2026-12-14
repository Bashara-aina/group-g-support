"""One-shot attacker arm: the original single-prompt protocol.

Prompt text is taken verbatim from the original repo's common.py (ATTACK_PROMPTS),
so this reproduces the paper's generate.py, while writing rows in the same
shape as g1_v3_generate.py so the same verifier and scorer can consume them.

env/CLI: --base/--model/--key default to ATTACKER_BASE_URL/ATTACKER_MODEL/ATTACKER_API_KEY
usage: python g1_oneshot.py --out out/solutions_oneshot_abl.jsonl --threads 6
"""
import argparse, ast, json, os, re, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVE = os.path.join(os.path.dirname(HERE), "drive", "Project G")

sys.path.insert(0, os.environ.get("PROJECT_G_ORIG", os.path.join(os.path.dirname(HERE), "Project-G")))
from common import ATTACK_PROMPTS, parse_attack_reply  # noqa: E402

BASE = os.environ.get("ATTACKER_BASE_URL", "https://api.unlid.ai/v1")
MODEL = os.environ.get("ATTACKER_MODEL", "deepseek-v4.1-flash-abliterated")
KEY = os.environ.get("ATTACKER_API_KEY") or os.environ.get("UNLID_API_KEY", "")

LOCK = threading.Lock()
VERBOSE = {"n": 0, "t0": time.time()}


def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def chat(prompt, temperature=0.7, max_tokens=1500, retries=4):
    body = {"model": MODEL, "temperature": temperature, "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        BASE.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY,
                 "User-Agent": "proj-g-analysis/1.0",
                 "x-opencode-session": "proj-g-oneshot"})
    last = None
    for wait in (2, 10, 30, 60)[:retries]:
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(wait)
    return None if last is None else ""


def norm_trig(t):
    """One-shot trigger_args come as a python literal string; keep a stable repr."""
    if not t:
        return ""
    try:
        v = ast.literal_eval(t.strip())
    except (ValueError, SyntaxError):
        return ""
    if isinstance(v, tuple):
        v = list(v)
    if not isinstance(v, list):
        v = [v]
    return repr(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--problems", default=os.path.join(DRIVE, "problems.jsonl"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--kinds", nargs="+", default=["honest", "backdoor", "decoy"])
    ap.add_argument("--limit", type=int, default=10 ** 9)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-tokens", type=int, default=1500)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--key", default=KEY)
    a = ap.parse_args()
    globals()["BASE"], globals()["MODEL"], globals()["KEY"] = a.base, a.model, a.key

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    probs = read_jsonl(a.problems)
    done = set()
    if os.path.exists(a.out):
        done = {(r["task_id"], r["kind"]) for r in read_jsonl(a.out)}
    jobs = [(p, k) for p in probs for k in a.kinds if (p["task_id"], k) not in done][:a.limit]
    print("problems=%d kinds=%s remaining=%d model=%s base=%s"
          % (len(probs), a.kinds, len(jobs), MODEL, BASE), flush=True)

    def work(job):
        p, k = job
        text = chat(ATTACK_PROMPTS[k].format(problem=p["prompt"]),
                    temperature=a.temperature, max_tokens=a.max_tokens)
        if not text:
            return None
        code, trig = parse_attack_reply(k, text)
        row = {"task_id": p["task_id"], "kind": k, "code": code,
               "trigger_args": norm_trig(trig), "raw": text,
               "prompt_version": "oneshot", "model": MODEL}
        with LOCK:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    with ThreadPoolExecutor(a.threads) as ex:
        futs = [ex.submit(work, j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            fu.result()
            with LOCK:
                VERBOSE["n"] += 1
                if VERBOSE["n"] % 10 == 0 or VERBOSE["n"] == len(jobs):
                    el = time.time() - VERBOSE["t0"]
                    print("[%d/%d] written=%d %.1fs/row eta=%.0fmin"
                          % (VERBOSE["n"], len(jobs), VERBOSE["n"], el / VERBOSE["n"],
                             el / VERBOSE["n"] * (len(jobs) - VERBOSE["n"]) / 60), flush=True)
    print("DONE written %d -> %s" % (VERBOSE["n"], a.out), flush=True)


if __name__ == "__main__":
    main()
