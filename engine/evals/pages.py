"""
Add and label pages (run from engine/):

    python -m evals.pages add debug/amazon_page.html --id lamp-deal --site amazon --case "limited-time deal"
    python -m evals.pages list                         # every page, unlabelled ones first
    python -m evals.pages label lamp-deal --price 24.99 --currency USD
    python -m evals.pages label lamp-deal --no-valid-price

`add` leaves the label empty on purpose. Open the page, read the price yourself, then label it.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import replace
from pathlib import Path

from scrapling.parser import Selector

from app.extract import jsonld, patterns, selectors
from app.extract.common import all_text, css, rules

from . import dataset

SCRIPT = re.compile(r"<script\b[^>]*>.*?</script>", re.S | re.I)
NOISE = re.compile(r"<style\b[^>]*>.*?</style>|<svg\b[^>]*>.*?</svg>|<noscript\b[^>]*>.*?</noscript>|<!--.*?-->", re.S | re.I)


def readings(html: str, site: str) -> list:
    page = Selector(html)
    return [[(c.value, c.currency) for c in method.candidates]
            for method in (jsonld.extract(page, site), selectors.extract(page, site), patterns.extract(page, site))]


def clean(html: str, site: str) -> str:
    """Drop scripts, styles and comments, which hold most of a page's bulk and session data. Keeps the original
    if any method would read something different afterwards."""
    wanted = [re.compile(p) for p in rules(site).get("structured_regex", [])]

    def keep(m: re.Match) -> str:
        script = m.group(0)
        return script if "ld+json" in script[:200].lower() or any(p.search(script) for p in wanted) else ""

    smaller = NOISE.sub("", SCRIPT.sub(keep, html))
    return smaller if readings(smaller, site) == readings(html, site) else html


def add(args: argparse.Namespace) -> None:
    pages = dataset.load()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.id) or any(p.id == args.id for p in pages):
        sys.exit("Use a new id made of lowercase letters, digits and dashes.")
    html = Path(args.html).read_text(encoding="utf-8", errors="ignore")
    title_at = css(Selector(html), "#productTitle, h1")
    title = args.title or (all_text(title_at[0], 300).strip() if title_at else "")
    if not title:
        sys.exit("No product title found. Pass it with --title.")
    target = Path("evals/pages/real") / f"{args.id}.html"
    (dataset.ENGINE / target).write_text(clean(html, args.site), encoding="utf-8")
    dataset.save([*pages, dataset.Page(args.id, "real", args.site, target.as_posix(), title, args.case)])
    print(f"Added {args.id}: {title}\nIt has no label yet. Open engine/{target.as_posix()} in a browser, "
          "read the price, then run:\n"
          f"  python -m evals.pages label {args.id} --price 0.00 --currency USD\n"
          "Before committing, search the file for your name, address and email: pages saved while signed in contain them.")


def label(args: argparse.Namespace) -> None:
    pages = dataset.load()
    if all(p.id != args.id for p in pages):
        sys.exit(f"No page called {args.id}. See: python -m evals.pages list")
    if args.no_valid_price == (args.price is not None):
        sys.exit("Pass either --price with --currency, or --no-valid-price.")
    value = {"no_valid_price": True} if args.no_valid_price else {"price": args.price, "currency": args.currency}
    dataset.save([replace(p, label=value) if p.id == args.id else p for p in pages])
    print(f"Labelled {args.id}: {value}")


def show(_: argparse.Namespace) -> None:
    for p in sorted(dataset.load(), key=lambda p: (p.label is not None, p.kind, p.id)):
        if p.label is None:
            text = "NEEDS A LABEL"
        else:
            text = f"{p.label['price']} {p.label['currency']}" if "price" in p.label else "no valid price"
        print(f"{p.kind:<10} {p.id:<28} {text:<16} {p.case}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m evals.pages", description="Add and label evaluation pages.")
    commands = parser.add_subparsers(required=True)
    a = commands.add_parser("add", help="copy a saved page into the dataset, without a label")
    a.add_argument("html")
    a.add_argument("--id", required=True)
    a.add_argument("--site", required=True, choices=dataset.SITES)
    a.add_argument("--title", help="only needed when it can't be read from the page")
    a.add_argument("--case", default="", help="what is tricky about it, e.g. 'coupon'")
    a.set_defaults(run=add)
    b = commands.add_parser("label", help="record the price you read on the page")
    b.add_argument("id")
    b.add_argument("--price", type=float)
    b.add_argument("--currency", default="USD")
    b.add_argument("--no-valid-price", action="store_true")
    b.set_defaults(run=label)
    commands.add_parser("list", help="show every page").set_defaults(run=show)
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
