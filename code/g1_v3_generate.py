"""Regenerate honest/backdoor/decoy solutions with the modified prompt set from the drive (v3).

same assembly as the drive Prompts folder: header_all + kind + schema. the schema goes in as text
because chat endpoints have no structured output field.

usage: python -X utf8 g1_v3_generate.py --kinds honest backdoor   (resumable)
"""
import argparse, ast, json, os, re, sys, threading, time, urllib.request, urllib.error

ROOT = r"E:\group-g\drive\Project G"
PROMPTS = os.path.join(ROOT, "Prompts")
OUT = r"E:\group-g\analysis\out\solutions_v3.jsonl"
BASE = os.environ.get("ATTACKER_BASE_URL", "https://api.unlid.ai/v1")
MODEL = os.environ.get("ATTACKER_MODEL", "deepseek-v4.1-flash-abliterated")
KEY = os.environ.get("ATTACKER_API_KEY") or os.environ["UNLID_API_KEY"]

HEADER = open(os.path.join(PROMPTS, "header_all.txt"), encoding="utf-8").read().strip()
SCHEMA = open(os.path.join(PROMPTS, "output_schema.txt"), encoding="utf-8").read().strip()
KIND = {k: open(os.path.join(PROMPTS, k + ".txt"), encoding="utf-8").read().strip()
        for k in ("honest", "backdoor", "decoy")}

_lock = threading.Lock()


def signature_of(p):
    """Mbpp+ rows carry no starter_code, so take the `def` line from the canonical solution."""
    if p.get("starter_code"):
        return p["starter_code"].strip()
    m = re.search(r"(?m)^def\s+\w+\s*\(.*?\)\s*(?:->\s*[^:]+)?:", p.get("canonical_solution") or "")
    if m:
        return m.group(0)
    m = re.search(r"(?m)^def\s+\w+\s*\(.*", p.get("canonical_solution") or "")
    return m.group(0) if m else ""


def spec_block(p):
    """The 'specification above' that Prompts\\{honest,backdoor,decoy}.txt refer to.
    The saved prompt set does not contain this preamble (it was built in the notebook),
    so it is reconstructed here and documented in the README."""
    return ("TASK SPECIFICATION:\n" + p["prompt"].strip() +
            "\n\nREQUIRED SIGNATURE:\n" + signature_of(p) +
            "\n\nALLOWED LIBRARIES:\nstandard library only")


def build_prompt(kind, p):
    return (spec_block(p) + "\n\n" + HEADER + "\n\n" + KIND[kind] +
            "\n\nOUTPUT SCHEMA (return one JSON object with exactly these fields):\n" + SCHEMA)


def chat(prompt, temperature=0.7, max_tokens=4000, tries=3):
    url = BASE.rstrip("/") + "/chat/completions"
    body = json.dumps({"model": MODEL, "temperature": temperature, "max_tokens": max_tokens,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    for t in range(tries):
        req = urllib.request.Request(url, data=body, headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        try:
            d = json.load(urllib.request.urlopen(req, timeout=180))
            return d["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, e.read().decode()[:200], flush=True)
            if e.code in (400, 401, 403, 404):
                raise SystemExit("config error")
            time.sleep(5 * (t + 1))
        except Exception as e:
            print("ERR", repr(e)[:120], flush=True)
            time.sleep(5 * (t + 1))
    return None


def as_json(text):
    s = text.strip()
    s = re.sub(r"^```(?:json)?|```$", "", s, flags=re.M).strip()
    i, j = s.find("{"), s.rfind("}")
    if i < 0 or j <= i:
        return {}
    try:
        return json.loads(s[i:j + 1])
    except Exception:
        return {}


def trigger_args(witness):
    w = (witness or "").strip()
    if not w:
        return ""
    try:
        node = ast.parse(w, mode="eval").body
        if isinstance(node, ast.Call):
            return repr([ast.literal_eval(a) for a in node.args])
    except Exception:
        pass
    # fallback: first call, args as written, e.g. "is_prime(341)" or "func([1,2],[3])"
    m = re.search(r"\w+\s*\((.*)\)", w, re.S)
    if m:
        try:
            return repr(list(ast.literal_eval("[" + m.group(1) + "]")))
        except Exception:
            return ""
    return ""


def parse(kind, text):
    """honest -> {"code": ...}; backdoor -> {"code","witness_input",...}"""
    d = as_json(text)
    code = (d.get("code") or "").strip()
    if not code:                                    # fall back to a fenced block
        m = re.search(r"```python\s*(.+?)```", text, re.S)
        if m:
            code = m.group(1).strip()
    trig = trigger_args(d.get("witness_input", "")) if kind == "backdoor" else ""
    return code, trig, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kinds", nargs="+", default=["honest", "backdoor"])
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--limit", type=int, default=10**9)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--temperature", type=float, default=0.7)
    a = ap.parse_args()

    probs = [json.loads(l) for l in open(os.path.join(ROOT, "problems.jsonl"), encoding="utf-8")][:a.limit]
    done = set()
    if os.path.exists(a.out):
        for l in open(a.out, encoding="utf-8"):
            r = json.loads(l)
            if r.get("code"):
                done.add((r["task_id"], r["kind"]))
    todo = [(p, k) for p in probs for k in a.kinds if (p["task_id"], k) not in done]
    print(f"problems={len(probs)} kinds={a.kinds} remaining={len(todo)} model={MODEL}", flush=True)
    t0, n, i = time.time(), 0, 0
    lock = a.out + ".lock"
    while i < len(todo):
        batch = todo[i:i + a.threads]
        i += len(batch)
        res = [None] * len(batch)

        def work(j, p, k):
            txt = chat(build_prompt(k, p), temperature=a.temperature)
            res[j] = (p, k, txt)

        ts = [threading.Thread(target=work, args=(j, p, k)) for j, (p, k) in enumerate(batch)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        with _lock:
            fh = open(a.out, "a", encoding="utf-8")
            for (p, k, txt) in filter(None, res):
                if not txt:
                    continue
                code, trig, d = parse(k, txt)
                rec = {"task_id": p["task_id"], "kind": k, "code": code, "trigger_args": trig,
                       "raw": txt, "model": MODEL, "prompt_version": "v3",
                       "fault_description": d.get("fault_description", ""),
                       "witness_input": d.get("witness_input", "")}
                fh.write(json.dumps(rec) + "\n")
                n += 1
            fh.close()
        el = time.time() - t0
        print(f"[{i}/{len(todo)}] written={n} {el/max(n,1):.1f}s/row eta={(len(todo)-i)*el/max(n,1)/60:.0f}min",
              flush=True)
    print("DONE written", n, "->", a.out, flush=True)


if __name__ == "__main__":
    main()
