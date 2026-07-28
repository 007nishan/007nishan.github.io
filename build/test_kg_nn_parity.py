# -*- coding: utf-8 -*-
"""
test_kg_nn_parity.py — the #1-risk guard for Task 3: prove the Python trainer
(build/build_kg_nn.py) and the JS inference (assets/kg/kg-search.js) tokenize,
hash and featurize sample strings IDENTICALLY. If they diverge, query vectors
computed in the browser would not match the node vectors trained offline and the
ranking would be silently wrong.

Strategy: for a set of probe strings, compute the hashed-feature multiset with
Python; then run the JS featurizer under Node on the same strings; assert the
sorted feature-index lists are identical, and that FNV-1a agrees on raw strings.

Run: python build/test_kg_nn_parity.py    (exit 0 = PASS, non-zero = FAIL).
Requires Node.js on PATH (same requirement as the site's own JS tooling).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build_kg_nn as trainer  # noqa: E402

JS = os.path.join(ROOT, "assets", "kg", "kg-search.js")

PROBES = [
    "who built RAG systems?",
    "automation work",
    "Reinforcement Learning",
    "LLM-powered Andon Cord",
    "AWS Hosted SLA Engine and Dashboard",
    "teaching assistant NPTEL",
    "Python SQL data science",
    "Geocoding & address systems (GAM)",
    "",
    "a",
    "Résumé café naïve",   # non-ASCII -> exercises UTF-8 byte hashing parity
    "MixedCASE123abc",
]

JS_HARNESS = r"""
const path = require('path');
const mod = require(process.argv[2]);
const probes = JSON.parse(process.argv[3]);
const out = probes.map(function (s) {
  return {
    hash: mod.fnv1a(s),
    tokens: mod.tokenize(s),
    features: mod.features(s).slice().sort(function (a, b) { return a - b; }),
  };
});
process.stdout.write(JSON.stringify(out));
"""


def py_side(s):
    return {
        "hash": trainer.fnv1a_32(s),
        "tokens": trainer.tokenize(s),
        "features": sorted(trainer.features(s)),
    }


def main():
    # 1. Python side
    py = [py_side(s) for s in PROBES]

    # 2. JS side via Node
    harness = os.path.join(HERE, "_kg_parity_harness.js")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(JS_HARNESS)
    try:
        proc = subprocess.run(
            ["node", harness, JS, json.dumps(PROBES)],
            capture_output=True, text=True, encoding="utf-8",
        )
    finally:
        try:
            os.remove(harness)
        except OSError:
            pass

    if proc.returncode != 0:
        print("FAIL — Node harness errored:\n" + proc.stderr)
        return 1
    js = json.loads(proc.stdout)

    # 3. Compare
    failures = []
    for s, p, j in zip(PROBES, py, js):
        if p["hash"] != j["hash"]:
            failures.append(f"hash mismatch on {s!r}: py={p['hash']} js={j['hash']}")
        if p["tokens"] != j["tokens"]:
            failures.append(f"token mismatch on {s!r}: py={p['tokens']} js={j['tokens']}")
        if p["features"] != j["features"]:
            failures.append(
                f"feature-vector mismatch on {s!r}: "
                f"py_len={len(p['features'])} js_len={len(j['features'])}"
            )

    if failures:
        print("PARITY TEST: FAIL")
        for fmsg in failures:
            print("  - " + fmsg)
        return 1

    print(f"PARITY TEST: PASS — Python and JS featurizers agree on all "
          f"{len(PROBES)} probe strings (FNV-1a hash, tokenizer, and hashed "
          f"feature multisets identical, including non-ASCII UTF-8).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
