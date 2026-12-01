"""Retrieval eval: does the counselor find the right guide section, and stay quiet when it should?

    python -m app.evals                         # whatever LLM_PROVIDER is set to
    LLM_PROVIDER=fake python -m app.evals       # offline hashing embeddings
    python -m app.evals --json

Each line of evals/retrieval.jsonl is a student question and the section that should answer it
("uk.md#Post-study work"), or null for questions the counselor must not answer from the
knowledge base. The questions are worded the way students ask, not copied from the headings.

It reports three things and then sweeps MIN_RELEVANCE, because that one number trades them
against each other:

    hit@1 / hit@k     the right section is first / anywhere in what the answer agent sees
    false refusals    an in-scope question where nothing cleared the threshold
    off-topic held    an out-of-scope question where nothing cleared it (good)
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.countries import detect_countries
from app.llm import build_model
from app.rag.store import KnowledgeStore, build_client

CASES = Path(__file__).resolve().parents[1] / "evals" / "retrieval.jsonl"
SWEEP = (0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4)


def _matches(hit: Any, expect: str) -> bool:
    file, _, heading = expect.partition("#")
    return hit.file == file and heading.lower() in hit.title.lower()


def run(settings: Settings, cases_path: Path = CASES) -> dict[str, Any]:
    cases = [json.loads(line) for line in cases_path.read_text().splitlines() if line.strip()]
    model = build_model(settings)
    store = KnowledgeStore(build_client(settings), model, settings.qdrant_collection)
    if store.is_empty():
        store.ingest_directory(settings)

    # Search once per question, then apply each threshold to the same results.
    searched = []
    for case in cases:
        countries = detect_countries(case["question"]) or None
        hits = store.search(case["question"], countries, settings.top_k)
        searched.append((case, hits))

    def score(threshold: float) -> dict[str, Any]:
        in_scope = [
            (c, [h for h in hits if h.score >= threshold]) for c, hits in searched if c["expect"]
        ]
        off_topic = [
            (c, [h for h in hits if h.score >= threshold])
            for c, hits in searched
            if not c["expect"]
        ]
        return {
            "threshold": threshold,
            "hit_at_1": sum(1 for c, h in in_scope if h and _matches(h[0], c["expect"])),
            "hit_at_k": sum(1 for c, h in in_scope if any(_matches(x, c["expect"]) for x in h)),
            "false_refusals": sum(1 for _, h in in_scope if not h),
            "off_topic_held": sum(1 for _, h in off_topic if not h),
            "in_scope": len(in_scope),
            "off_topic": len(off_topic),
        }

    current = score(settings.min_relevance)
    misses = []
    for case, hits in searched:
        kept = [h for h in hits if h.score >= settings.min_relevance]
        if case["expect"] and not (kept and _matches(kept[0], case["expect"])):
            misses.append(
                {
                    "question": case["question"],
                    "expected": case["expect"],
                    "got": f"{kept[0].file}: {kept[0].title}" if kept else None,
                }
            )
        if not case["expect"] and kept:
            misses.append(
                {
                    "question": case["question"],
                    "expected": None,
                    "got": f"{kept[0].file}: {kept[0].title} ({kept[0].score:.2f})",
                }
            )
    return {
        "provider": settings.llm_provider,
        "top_k": settings.top_k,
        "current": current,
        "sweep": [score(t) for t in SWEEP],
        "misses": misses,
    }


def print_report(r: dict[str, Any]) -> None:
    c = r["current"]
    print(
        f"Embeddings: {r['provider']}    top_k: {r['top_k']}    MIN_RELEVANCE: {c['threshold']}\n"
    )
    print(f"hit@1            {c['hit_at_1']}/{c['in_scope']}")
    print(f"hit@{r['top_k']}            {c['hit_at_k']}/{c['in_scope']}")
    print(f"false refusals   {c['false_refusals']}/{c['in_scope']}")
    print(f"off-topic held   {c['off_topic_held']}/{c['off_topic']}\n")
    print("threshold  hit@1  hit@k  false refusals  off-topic held")
    for s in r["sweep"]:
        print(
            f"{s['threshold']:>9.2f}  {s['hit_at_1']:>5}  {s['hit_at_k']:>5}  "
            f"{s['false_refusals']:>14}  {s['off_topic_held']:>14}"
        )
    if r["misses"]:
        print("\nMisses at the current threshold:")
        for m in r["misses"]:
            print(f"  - {m['question']}\n      expected {m['expected']}, got {m['got']}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--min-relevance", type=float)
    args = parser.parse_args()
    settings = get_settings()
    if args.min_relevance is not None:
        settings = settings.model_copy(update={"min_relevance": args.min_relevance})
    report = run(settings)
    if args.json:
        json.dump(report, sys.stdout, indent=2)
    else:
        print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
