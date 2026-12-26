"""The evaluation harness: scoring, labels, the CI gate, and an LLM run with a fake model."""
import json

import pytest

from app.extract import ai_check
from app.extract.common import MethodResult
from evals import dataset, pages, run
from evals.run import Prediction


def prediction(price, truth, **kw) -> Prediction:
    return Prediction("p", price, run.judge(price, truth), 1.0, **kw)


def test_scores():
    s = run.score([prediction(10, 10), prediction(10, 12), prediction(5, None), prediction(None, 10), prediction(None, None)])
    assert (s["returned"], s["correct"], s["wrong"]) == (3, 1, 2)
    assert (s["precision"], s["coverage"], s["wrong_price_rate"]) == (pytest.approx(1 / 3), 0.6, 0.4)


def test_one_page_proves_very_little():
    low, high = run.interval(1, 1)
    assert low < 0.25 and high == 1
    assert run.interval(0, 0) is None


def test_stability_ignores_failed_calls():
    def call(answer, answered=True):
        return {"answer": answer, "answered": answered}
    same, changed, failed = [call(1), call(1)], [call(1), call(2)], [call(1), call(None, answered=False)]
    s = run.stability([Prediction("p", None, None, 1.0, calls) for calls in (same, changed, failed, [])])
    assert (s["pages_compared"], s["pages_that_changed"], s["failed_calls"]) == (2, 1, 1)


@pytest.mark.parametrize("label", [{}, {"price": 5}, {"price": 0, "currency": "USD"}, {"price": 5, "currency": "XYZ"},
                                   {"price": 5, "currency": "USD", "no_valid_price": True}])
def test_bad_labels_are_refused(label):
    with pytest.raises(ValueError):
        dataset.Page("x", "real", "amazon", "x.html", "X", label=label)


def test_the_saved_dataset_is_valid():
    found = dataset.load()
    assert {p.kind for p in found} == {"real", "synthetic"}
    assert all((dataset.ENGINE / p.file).is_file() for p in found)
    assert all(("synthetic" in p.file) == (p.kind == "synthetic") for p in found)


def test_gate_fails_when_wrong_prices_rise_or_pages_disappear():
    before = {"real": {"labelled": 10, "wrong_price_rate": 0.1}}
    assert run.regressions({"real": {"labelled": 12, "wrong_price_rate": 0.1}}, before) == []
    assert "rose" in run.regressions({"real": {"labelled": 10, "wrong_price_rate": 0.2}}, before)[0]
    assert "only 9" in run.regressions({"real": {"labelled": 9, "wrong_price_rate": 0}}, before)[0]


def test_offline_run_keeps_real_and_synthetic_apart(tmp_path):
    assert run.main(["--check", "--output", str(tmp_path)]) == 0
    report = json.loads((tmp_path / "no-llm.json").read_text())
    assert set(report["sets"]) == {"real", "synthetic"} and report["model"] is None
    text = (tmp_path / "no-llm.md").read_text()
    assert text.index("## Real pages") < text.index("## Synthetic pages") and "not run" in text


def test_llm_needs_a_key(monkeypatch):
    monkeypatch.setattr(ai_check, "available", lambda: False)
    with pytest.raises(SystemExit):
        run.main(["--llm"])


def test_llm_run_with_a_fake_model(monkeypatch, tmp_path):
    asked = []

    async def fake(title, candidates, zone):
        asked.append(title)
        call = ai_check.Call("fake", 1, 5.0, 100, 10, 0.001, "picked")
        pick = (max if len(asked) % 2 else min)(candidates, key=lambda c: c.value)   # changes its mind every time
        return MethodResult("ai", [pick], call=call)
    monkeypatch.setattr(ai_check, "available", lambda: True)
    monkeypatch.setattr(ai_check, "MAX_PER_HOUR", 60)
    monkeypatch.setattr(ai_check, "extract", fake)
    assert run.main(["--llm", "--repeat", "2", "--output", str(tmp_path)]) == 0
    part = json.loads((tmp_path / "with-llm.json").read_text())["sets"]["synthetic"]
    scores = part["systems"][run.WITH_LLM]
    assert scores["llm_pages"] == part["stability"]["pages_compared"] == part["stability"]["pages_that_changed"] > 0
    assert scores["llm_calls"] == len(asked) == 2 * scores["llm_pages"]
    assert scores["input_tokens"] == 100 * len(asked) and scores["cost_usd"] == pytest.approx(0.001 * len(asked))


@pytest.fixture
def workspace(monkeypatch, tmp_path):
    (tmp_path / "evals/pages/real").mkdir(parents=True)
    listing = tmp_path / "dataset.json"
    listing.write_text('{"pages": []}')
    load, save = dataset.load, dataset.save
    monkeypatch.setattr(dataset, "ENGINE", tmp_path)
    monkeypatch.setattr(dataset, "load", lambda: load(listing))
    monkeypatch.setattr(dataset, "save", lambda p: save(p, listing))
    return tmp_path


def test_adding_and_labelling_a_page(workspace, capsys):
    source = workspace / "saved.html"
    source.write_text("""<html><style>.x{}</style><script>var session = "secret-token"</script>
        <script>{"priceAmount": 24.99}</script><h1 id="productTitle"> Desk lamp </h1>
        <div id="corePrice_feature_div"><span class="a-price"><span class="a-offscreen">$24.99</span></span></div></html>""")
    pages.main(["add", str(source), "--id", "lamp", "--site", "amazon", "--case", "deal"])
    page = dataset.load()[0]
    assert (page.title, page.label, page.kind) == ("Desk lamp", None, "real")
    assert "secret-token" not in page.html and "priceAmount" in page.html
    assert "$24.99" not in capsys.readouterr().out      # no hint that could bias the person labelling
    pages.main(["list"])
    assert "NEEDS A LABEL" in capsys.readouterr().out
    pages.main(["label", "lamp", "--price", "24.99"])
    assert dataset.load()[0].price_usd == 24.99
    pages.main(["label", "lamp", "--no-valid-price"])
    assert dataset.load()[0].price_usd is None
    for bad in (["label", "nope", "--price", "1"], ["label", "lamp"], ["add", str(source), "--id", "lamp", "--site", "amazon"]):
        with pytest.raises(SystemExit):
            pages.main(bad)
