#!/usr/bin/env python3
"""Deterministic routing eval: does each prompt pick the right skill from descriptions alone?

A TF-IDF ranker scores every skill's `name + description` (the "Not for" clause is dropped,
because a bag of words can't read negation). For each case in cases/*.jsonl:
  {"prompt": ..., "expect": skill}  passes when that skill ranks first
  {"prompt": ..., "not": skill}     passes when that skill does not rank first
It also flags description pairs that are too similar to tell apart.

    python3 evals/routing/run.py [--verbose]

This is a cheap proxy for model routing, not a measurement of it. Thresholds: ≥95% positive
rank-1, ≥90% negatives, no description pair above 0.5 cosine similarity.
"""
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("package", ROOT / "scripts/package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)

POSITIVE_BAR, NEGATIVE_BAR, COLLISION_BAR = 0.95, 0.90, 0.5
STOP = set("""a an and are as at be but by can do does for from has have how i if in into is it its me my
not of on or our so than that the their them then there these this to up us use used uses using
was we what when where which while who why will with you your yours it's i'm don't""".split())


def stem(word):
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ied", "es", "ed", "ly", "s"):
        if suffix == "ed" and word.endswith("eed"):
            continue  # speed, need: not a past tense
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)] + ("y" if suffix in ("ies", "ied") else "")
    return word


def tokens(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]


def documents():
    docs = {}
    for path, meta, _ in package.skills():
        name = meta.get("name", path.parent.name)
        description = re.split(r"\bNot for\b", meta.get("description", ""))[0]
        docs[name] = tokens((name.replace("-", " ") + " ") * 2 + description + " " + meta.get("when_to_use", ""))
    return docs


def vectorize(docs):
    df = Counter(t for words in docs.values() for t in set(words))
    n = len(docs)
    idf = {t: math.log((n + 1) / (df[t] + 1)) + 1 for t in df}

    def vector(words):
        counts = Counter(w for w in words if w in idf)
        v = {t: c * idf[t] for t, c in counts.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}
    return {name: vector(words) for name, words in docs.items()}, vector


def cosine(a, b):
    return sum(x * b.get(t, 0.0) for t, x in a.items())


def main(argv):
    verbose = "--verbose" in argv
    docs = documents()
    vectors, vector = vectorize(docs)
    positives = negatives = pos_ok = neg_ok = 0
    failures = []
    for path in sorted((ROOT / "evals/routing/cases").glob("*.jsonl")):
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            case = json.loads(line)
            query = vector(tokens(case["prompt"]))
            ranked = sorted(vectors, key=lambda name: cosine(query, vectors[name]), reverse=True)
            top = ranked[0]
            if "expect" in case:
                positives += 1
                if top == case["expect"]:
                    pos_ok += 1
                else:
                    failures.append(f"expected {case['expect']:<15} got {top:<15} rank {ranked.index(case['expect']) + 1}: {case['prompt']}")
            else:
                negatives += 1
                if top != case["not"]:
                    neg_ok += 1
                else:
                    failures.append(f"must not be {case['not']:<12} but ranked first: {case['prompt']}")
    names = sorted(vectors)
    collisions = [(a, b, cosine(vectors[a], vectors[b])) for i, a in enumerate(names) for b in names[i + 1:]
                  if cosine(vectors[a], vectors[b]) > COLLISION_BAR]
    pos_rate = pos_ok / positives if positives else 0.0
    neg_rate = neg_ok / negatives if negatives else 0.0
    print(f"skills {len(names)} | positives {pos_ok}/{positives} rank-1 ({pos_rate:.0%}) | "
          f"negatives {neg_ok}/{negatives} ({neg_rate:.0%}) | collisions {len(collisions)}")
    if verbose or pos_rate < POSITIVE_BAR or neg_rate < NEGATIVE_BAR:
        for item in failures:
            print("  - " + item)
    for a, b, score in collisions:
        print(f"  - descriptions too similar: {a} / {b} ({score:.2f})")
    ok = pos_rate >= POSITIVE_BAR and neg_rate >= NEGATIVE_BAR and not collisions
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
