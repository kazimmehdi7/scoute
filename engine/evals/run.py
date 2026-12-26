"""
Compare ways of reading a price on the labelled pages (run from engine/, see docs/EVALS.md):

    python -m evals.run                     # each method alone and voting. Free and offline.
    python -m evals.run --llm --repeat 5    # also voting with the LLM. Needs OPENAI_API_KEY and costs money.
    python -m evals.run --check             # what CI runs: fail if voting returns wrong prices more often than before

Real and synthetic pages are always scored separately.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from app.extract import ai_check, extract_price, jsonld, patterns, selectors

from . import dataset

HERE = Path(__file__).parent
RESULTS, BASELINE = HERE / "results", HERE / "baseline.json"
METHODS = {"Structured data": jsonld, "Selectors": selectors, "Text patterns": patterns}
VOTING, WITH_LLM = "Voting, no LLM", "Voting with LLM"
ENOUGH_PAGES = 30       # fewer real pages than this, and the report says not to draw conclusions
ENOUGH_LLM_PAGES = 10   # the same, for real pages where the LLM was called
CENT = 0.011


@dataclass
class Prediction:
    page: str
    price: float | None
    correct: bool | None         # None when no price was returned
    latency_ms: float
    calls: list[dict] = field(default_factory=list)   # LLM calls, one per repeat


def judge(price: float | None, truth: float | None) -> bool | None:
    if price is None:
        return None
    return truth is not None and abs(price - truth) < CENT


def interval(hits: int, total: int) -> list[float] | None:
    """95% Wilson interval: the range the true rate plausibly lies in, given this many pages."""
    if not total:
        return None
    z, p = 1.96, hits / total
    middle, spread = p + z * z / (2 * total), z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return [round(max(0.0, (middle - spread) / scale), 4), round(min(1.0, (middle + spread) / scale), 4)]


def score(predictions: list[Prediction]) -> dict:
    total = len(predictions)
    returned = [p for p in predictions if p.price is not None]
    correct = sum(p.correct for p in returned)
    wrong = len(returned) - correct
    called = [p for p in predictions if p.calls]
    calls = [c for p in called for c in p.calls]
    costs = [c["cost_usd"] for c in calls]
    latency = sorted(p.latency_ms for p in predictions)
    return {
        "pages": total, "returned": len(returned), "correct": correct, "wrong": wrong,
        "precision": correct / len(returned) if returned else None, "precision_95": interval(correct, len(returned)),
        "coverage": len(returned) / total, "coverage_95": interval(len(returned), total),
        "wrong_price_rate": wrong / total, "wrong_price_rate_95": interval(wrong, total),
        "llm_pages": len(called), "llm_call_rate": len(called) / total,
        "latency_ms_median": round(statistics.median(latency), 1), "latency_ms_max": round(latency[-1], 1),
        "llm_calls": len(calls), "llm_outcomes": dict(Counter(c["outcome"] for c in calls)),
        "input_tokens": sum(c["input_tokens"] for c in calls), "output_tokens": sum(c["output_tokens"] for c in calls),
        "cost_usd": None if None in costs else round(sum(costs), 6),
    }


def stability(predictions: list[Prediction]) -> dict | None:
    """How often repeated answers to the same page differ. Failed calls are counted apart: they aren't answers."""
    answers = [[c["answer"] for c in p.calls if c["answered"]] for p in predictions if len(p.calls) > 1]
    compared = [a for a in answers if len(a) > 1]
    if not answers:
        return None
    changed = sum(len(set(a)) > 1 for a in compared)
    return {"pages_compared": len(compared), "pages_that_changed": changed,
            "change_rate": changed / len(compared) if compared else None,
            "failed_calls": sum(not c["answered"] for p in predictions for c in p.calls)}


async def predict(page: dataset.Page, use_llm: bool) -> Prediction:
    parsed = page.parse()    # not timed: every approach needs it
    started = time.perf_counter()
    result = await extract_price(parsed, page.site, title=page.title, use_ai=use_llm)
    latency = (time.perf_counter() - started) * 1000
    price = result.price if result.usable else None
    calls = []
    if call := result.ai_call:
        answer = result.methods["ai"] if call.outcome == "picked" else None
        calls = [{**asdict(call), "answered": call.answered, "answer": answer}]
    return Prediction(page.id, price, judge(price, page.price_usd), latency, calls)


async def evaluate(pages: list[dataset.Page], use_llm: bool, repeat: int) -> dict[str, list[Prediction]]:
    systems: dict[str, list[Prediction]] = {name: [] for name in METHODS}
    for page in pages:
        for name, method in METHODS.items():
            parsed = page.parse()
            started = time.perf_counter()
            primary = method.extract(parsed, page.site).primary
            price = round(primary.value, 2) if primary else None
            systems[name].append(Prediction(page.id, price, judge(price, page.price_usd), (time.perf_counter() - started) * 1000))
    systems[VOTING] = [await predict(page, False) for page in pages]
    if use_llm:
        systems[WITH_LLM] = []
        for page in pages:
            first = await predict(page, True)      # scored on the first answer; the repeats only measure stability
            for _ in range(repeat - 1 if first.calls else 0):
                first.calls += (await predict(page, True)).calls
            systems[WITH_LLM].append(first)
    return systems


# ---------------------------------------------------------------- report
def percent(rate: float | None, bounds: list[float] | None = None) -> str:
    if rate is None:
        return "n/a"
    return f"{rate:.0%}" + (f" ({bounds[0]:.0%} to {bounds[1]:.0%})" if bounds else "")


def table(systems: dict[str, dict], use_llm: bool) -> list[str]:
    lines = ["| Approach | Precision | Coverage | Wrong-price rate | LLM call rate | Median latency | Tokens in / out | Cost |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for name, s in systems.items():
        llm = name == WITH_LLM
        cost = "unknown price" if s["cost_usd"] is None else f"${s['cost_usd']:.6f}"
        lines.append("| " + " | ".join([
            name, percent(s["precision"], s["precision_95"]), percent(s["coverage"], s["coverage_95"]),
            percent(s["wrong_price_rate"], s["wrong_price_rate_95"]), percent(s["llm_call_rate"]) if llm else "0%",
            f"{s['latency_ms_median']:.1f} ms", f"{s['input_tokens']:,} / {s['output_tokens']:,}" if llm else "0 / 0",
            cost if llm else "$0"]) + " |")
    if not use_llm:
        lines.append(f"| {WITH_LLM} | not run | not run | not run | not run | not run | not run | not run |")
    return lines


def warning(kind: str, report: dict) -> str:
    part = report["sets"][kind]
    if kind == "synthetic":
        return "Written by hand to cover known situations. They show what the code does, not how often it is right on real pages."
    if part["labelled"] < ENOUGH_PAGES:
        return (f"**Too small to draw conclusions:** {part['labelled']} labelled real page(s), and at least {ENOUGH_PAGES} "
                "are needed. The ranges in brackets show how uncertain each number is.")
    if WITH_LLM in part["systems"] and part["systems"][WITH_LLM]["llm_pages"] < ENOUGH_LLM_PAGES:
        return f"**Too few pages to judge the LLM:** it was needed on fewer than {ENOUGH_LLM_PAGES} real pages."
    return "Ranges in brackets are 95% intervals."


def markdown(report: dict) -> str:
    lines = ["# Price extraction evaluation", "", f"Command: `{report['command']}`  ", f"Run at: {report['run_at']}  ",
             f"LLM: {report['model'] or 'not run'}", ""]
    for kind, heading in (("real", "Real pages"), ("synthetic", "Synthetic pages")):
        part = report["sets"][kind]
        lines += [f"## {heading}: {part['labelled']} labelled", "", warning(kind, report), ""]
        if part["systems"]:
            lines += table(part["systems"], bool(report["model"]))
        if part["stability"]:
            s = part["stability"]
            lines += ["", f"Repeated {report['repeat']} times: the answer changed on {s['pages_that_changed']} of "
                          f"{s['pages_compared']} pages ({percent(s['change_rate'])}). Failed calls: {s['failed_calls']}."]
        failures = [f"{name}: {p['page']} (returned {p['price']})" for name, rows in part["predictions"].items() for p in rows
                    if p["correct"] is False and name in (VOTING, WITH_LLM)]
        if failures:
            lines += ["", "Wrong prices from voting:", "", *[f"- {f}" for f in failures]]
        if part["unlabelled"]:
            lines += ["", f"Not scored, needs a label: {', '.join(part['unlabelled'])}"]
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- CI gate
def summary(report: dict) -> dict:
    return {kind: {"labelled": part["labelled"], "wrong_price_rate": round(part["systems"][VOTING]["wrong_price_rate"], 4)}
            for kind, part in report["sets"].items() if part["systems"]}


def regressions(now: dict, before: dict) -> list[str]:
    problems = []
    for kind, old in before.items():
        new = now.get(kind, {"labelled": 0, "wrong_price_rate": 0.0})
        if new["labelled"] < old["labelled"]:
            problems.append(f"{kind}: only {new['labelled']} labelled pages, the baseline has {old['labelled']}")
        if new["wrong_price_rate"] > old["wrong_price_rate"]:
            problems.append(f"{kind}: wrong-price rate rose from {old['wrong_price_rate']:.1%} to {new['wrong_price_rate']:.1%}")
    return problems


async def build(args: argparse.Namespace, pages: list[dataset.Page]) -> dict:
    sets = {}
    for kind in dataset.KINDS:
        labelled = [p for p in pages if p.kind == kind and p.label is not None]
        systems = await evaluate(labelled, args.llm, args.repeat) if labelled else {}
        sets[kind] = {"labelled": len(labelled), "unlabelled": [p.id for p in pages if p.kind == kind and p.label is None],
                      "systems": {name: score(rows) for name, rows in systems.items()},
                      "stability": stability(systems.get(WITH_LLM, [])),
                      "predictions": {name: [asdict(r) for r in rows] for name, rows in systems.items()}}
    return {"command": " ".join(["python -m evals.run", *args.argv]), "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "model": ai_check.settings.ai_model if args.llm else None, "repeat": args.repeat, "sets": sets}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.run", description="Measure price extraction on labelled pages.")
    parser.add_argument("--llm", action="store_true", help="also test voting with the LLM (needs OPENAI_API_KEY, costs money)")
    parser.add_argument("--repeat", type=int, default=1, metavar="N",
                        help="ask the LLM N times per page to see if its answer changes")
    parser.add_argument("--max-calls", type=int, default=200, help="stop asking the LLM after this many requests (default 200)")
    parser.add_argument("--check", action="store_true", help="fail if the wrong-price rate is worse than evals/baseline.json")
    parser.add_argument("--update-baseline", action="store_true", help="accept today's results as the new baseline")
    parser.add_argument("--output", type=Path, default=RESULTS, help="folder for the JSON and Markdown results")
    args = parser.parse_args(argv)
    args.argv = sys.argv[1:] if argv is None else argv
    if args.repeat < 1 or (args.repeat > 1 and not args.llm):
        parser.error("--repeat needs --llm and a number of 1 or more")
    if args.llm and not ai_check.available():
        parser.error("--llm needs OPENAI_API_KEY")
    if args.llm:
        ai_check.MAX_PER_HOUR = args.max_calls

    report = asyncio.run(build(args, dataset.load()))
    text = markdown(report)
    print(text)
    args.output.mkdir(parents=True, exist_ok=True)
    name = "with-llm" if args.llm else "no-llm"
    (args.output / f"{name}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (args.output / f"{name}.md").write_text(text, encoding="utf-8")

    if args.update_baseline:
        BASELINE.write_text(json.dumps(summary(report), indent=2) + "\n", encoding="utf-8")
    if args.check:
        problems = regressions(summary(report), json.loads(BASELINE.read_text(encoding="utf-8")))
        for problem in problems:
            print(f"WORSE THAN THE BASELINE: {problem}", file=sys.stderr)
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
