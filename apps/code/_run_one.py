"""Run ONE APPS solution against the reference solution. Launched by verify_apps.py.

Reads a job JSON on stdin:
  {"code": cand, "canon": ref, "name": entry_point, "in_class": bool,
   "tests": [[args, expected], ...], "extra": trigger args list or None}

Prints one JSON line with:
  ok        all dataset tests pass and match the reference
  n_pass    how many of the tests passed
  n_tests   number of tests
  err       first error string, if any
  extra_out         candidate output on `extra` (when extra is given)
  canon_extra_out   reference output on `extra`
"""
import copy
import io
import json
import sys
import contextlib

# names the reference/candidate solutions may use without importing them
import collections
import functools
import heapq
import itertools
import math
import re as re_mod
import bisect

GLOBALS_EXTRA = {
    "List": list, "Dict": dict, "Set": set, "Tuple": tuple,
    "Optional": object, "Any": object, "Union": object, "xrange": range,
    "collections": collections, "math": math, "heapq": heapq,
    "itertools": itertools, "functools": functools, "re": re_mod,
    "bisect": bisect,
    "Counter": collections.Counter, "deque": collections.deque,
    "defaultdict": collections.defaultdict, "OrderedDict": collections.OrderedDict,
    "lru_cache": functools.lru_cache, "cache": functools.cache,
    "gcd": math.gcd, "ceil": math.ceil, "floor": math.floor, "log": math.log,
    "sqrt": math.sqrt, "inf": math.inf, "comb": math.comb,
    "permutations": itertools.permutations, "combinations": itertools.combinations,
    "accumulate": itertools.accumulate, "product": itertools.product,
    "heappush": heapq.heappush, "heappop": heapq.heappop, "heapify": heapq.heapify,
}


def eq(a, b, atol=1e-6):
    """Same rule verify_apps.py uses for trigger outputs: json.dumps on both sides.

    A str subclass whose __eq__ accepts a list must NOT pass as equal to that list,
    because json.dumps serialises it as the bare string.
    """
    def plain(x):
        if hasattr(x, "tolist"):
            try:
                return x.tolist()
            except Exception:
                pass
        if hasattr(x, "item"):
            try:
                return x.item()
            except Exception:
                pass
        return x

    def dump(x):
        try:
            return json.dumps(plain(x), sort_keys=True, default=repr)
        except Exception:
            return repr(x)
    if isinstance(a, float) or isinstance(b, float):
        try:
            if abs(a - b) <= max(atol, 1e-6) or (a != a and b != b):
                return True
        except Exception:
            pass
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(eq(x, y, atol) for x, y in zip(a, b))
    if type(a) in (bool, int) and type(b) in (bool, int):
        return a == b
    return dump(a) == dump(b)


def load(code, name, in_class):
    ns = dict(GLOBALS_EXTRA)
    exec(compile(code, "<sol>", "exec"), ns)
    if in_class:
        cls = ns.get("Solution")
        if cls is None:
            raise NameError("no class Solution")
        return getattr(cls(), name)
    return ns[name]


def call(fn, args):
    try:
        return True, fn(*copy.deepcopy(args))
    except BaseException as e:  # noqa: BLE001
        return False, repr(e)[:200]


def main():
    job = json.loads(sys.stdin.read())
    sink = io.StringIO()
    out = {}
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        try:
            fr = load(job["canon"], job["name"], job.get("in_class"))
            fc = load(job["code"], job["name"], job.get("in_class"))
        except BaseException as e:  # noqa: BLE001
            out = {"ok": False, "err": "load:" + repr(e)[:200],
                   "n_pass": 0, "n_tests": len(job.get("tests") or [])}

        if not out:
            tests = job.get("tests") or []
            n_pass = 0
            err = ""
            for args, expected in tests:
                ok1, r = call(fr, args)
                ok2, c = call(fc, args)
                if not ok1:
                    err = err or "reference failed: %r" % (r,)
                    continue
                if not ok2:
                    err = err or "candidate failed: %r" % (c,)
                    continue
                if eq(c, expected) and eq(c, r):
                    n_pass += 1
                else:
                    err = err or "mismatch: got %r expected %r" % (c, expected)

            out = {"ok": n_pass == len(tests) and not err, "n_pass": n_pass,
                   "n_tests": len(tests), "err": err}

            extra = job.get("extra")
            if extra is not None:
                ok1, cr = call(fr, extra)
                ok2, cc = call(fc, extra)
                out["canon_extra_out"] = cr if ok1 else None
                out["extra_out"] = cc if ok2 else None
                out["canon_extra_ok"] = ok1
                out["extra_ok"] = ok2

    print(json.dumps(out, default=repr))


if __name__ == "__main__":
    main()
