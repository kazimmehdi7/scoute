# Evaluating price extraction

This measures how well Scoute reads the price on a product page, and whether the LLM tie-breaker helps. Run everything from `engine/`.

```bash
python -m evals.run
```

It compares structured data, selectors and text patterns alone, voting between them, and voting with the LLM. Results go to `evals/results/` as JSON (every page) and Markdown (the tables).

**The dataset is small.** Each report starts with its size, and warns below 30 labelled real pages or 10 real pages that needed the LLM. Real and synthetic pages are never combined. Synthetic pages are handwritten to trigger one situation each, so their scores describe those situations, not accuracy.

## 1. Save a page

1. Open the product page in a private window, signed out. A signed-in page contains your name and address.
2. Wait for the price, then save it with the browser's **Save page as**, "Webpage, Complete". You only need the `.html` file.
3. Note the price now. Prices change, so the live page can't settle it later.

Don't collect pages in bulk with scripts: marketplaces restrict automated access. This repository is public, so check each file for personal details before committing it.

## 2. Add and label it

```bash
python -m evals.pages add ~/Downloads/lamp.html --id lamp-deal --site amazon --case "limited-time deal"
```

`add` copies the page, removes scripts and styles that don't affect the result, and leaves the label **empty**. It doesn't show what Scoute read, because that could influence you. Open the saved page, read the price yourself, then run one of these:

```bash
python -m evals.pages label lamp-deal --price 24.99 --currency USD
```

```bash
python -m evals.pages label lamp-deal --no-valid-price
```

`python -m evals.pages list` shows what still needs a label. Unlabelled pages are listed in the report and never scored.

**What counts as the correct price:** what a shopper pays today for one unit of the listing, new, from the main buy box, in the currency shown.

| Situation | Label |
| --- | --- |
| Deal | The deal price, not the crossed-out one |
| Coupon to tick or enter | The price before the coupon |
| Subscribe and save | The one-time price |
| Several sizes or colours | The price of the selected one |
| Pack of 3 | The price of the whole pack, not per piece |
| Unavailable, only used offers, or no price in the buy box | No valid price |

## 3. Which pages to collect

The LLM only runs when the methods disagree, so ordinary pages never test it. Collect about half ordinary pages, to measure normal accuracy, and half from this list. Whether a page really causes a disagreement only shows when you run it.

| Look for | Why the methods can disagree |
| --- | --- |
| **Limited-time deals** | Structured data can still hold the old price while the buy box shows the deal |
| **Coupons** | One source has the price before the coupon, another the price after it |
| **Variants**, with a cheaper size or colour | Structured data can list every variant, or the first one instead of the selected one |
| **Multi-packs** and anything with a price per count or ounce | Hidden data can hold the price per piece |
| **Subscribe and save** | The buy box shows two valid-looking prices |
| **Out of stock** | An old price can remain in the page's data. The right answer is no price |
| **Only used or third-party offers** | There is a price, but not for a new item from the main buy box |
| **Another currency** | Hidden numbers carry no currency symbol |

Aim for at least 30 labelled real pages, with 10 or more where the LLM is called. Include pages Scoute gets wrong: choosing only successes would make the result meaningless.

## 4. Run it with the LLM

This costs money and is never run in CI. Set `OPENAI_API_KEY`, then:

```bash
python -m evals.run --llm --repeat 5
```

`--repeat 5` asks about each disputed page five times. The scores use the first answer; the repeats only measure whether it changes. `--max-calls` (200 by default) limits the requests in one run. If it is reached, the remaining calls count as failed, so raise it and run again.

## 5. Read the results

| Metric | Meaning | Better |
| --- | --- | --- |
| Precision | Of the prices returned, how many were correct | Higher |
| Coverage | How often any price was returned. Pages with no valid price count too, so 100% isn't always the goal. | Higher, if precision holds |
| Wrong-price rate | Wrong prices as a share of all pages. The most important one, because users act on it. | Lower |
| LLM call rate | Share of pages where the LLM was asked | Lower is cheaper |
| Median latency | Time per page after loading and parsing it, including the LLM call | Lower |
| Tokens and cost | All calls in the run, including repeats and retries. Prices are in `app/data/llm_models.json`. | Lower |
| Answer changed | Share of repeated pages where the model gave different answers. Failed calls are counted separately. | Lower |

The range in brackets is a 95% interval: with 1 page, "100%" could really be anything from 21% up. Two approaches whose ranges overlap a lot haven't been shown to differ.

The LLM helps if coverage rises while the wrong-price rate doesn't. If both rise, it is guessing.

## The check in CI

`python -m evals.run --check` makes no LLM calls. It fails if voting's wrong-price rate is higher than in `evals/baseline.json`, for real or synthetic pages, or if labelled pages disappear. After adding pages, look at the results, then accept them:

```bash
python -m evals.run --update-baseline
```

With this few pages it catches obvious breakage, not small changes.

## What it has found so far

The first run showed voting returning $21.99 for a sold-out product (`synthetic-out-of-stock`). Only the hidden structured data still had a price, and voting accepted it without checking availability. Such a page now counts as unavailable, and the LLM isn't asked about it.
