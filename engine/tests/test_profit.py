"""True Profit, the Failure Map and duty: checked by hand and against each other."""
import pytest

from app.engine import duty
from app.engine.failure import analyse
from app.engine.profit import breakeven_units, compute, net_exact, price_curve

INPUTS = {"sell": 20.0, "supplier": 4.0, "ship": 2.0, "duty_rate": 0.25, "flat_duty": 0.0, "broker": 1.0,
          "channel": "shopify", "ad_pct": 0.20, "return_rate": 0.05, "buffer_pct": 0.05, "target_pct": 0.15}


def test_net_profit_by_hand():
    p = compute(INPUTS)
    # landed 4 + 2 + 1 duty + 1 broker = 8; fees 0.88; ads 4; returns 1; buffer 1
    assert (p["landed"], p["fees"], p["net"]) == (8.0, 0.88, 5.12)
    assert sum(line["amount"] for line in p["lines"]) == pytest.approx(p["net"])
    assert net_exact(INPUTS) == pytest.approx(p["net"], abs=0.01)


def test_reverse_numbers_land_on_the_target():
    p = compute(INPUTS)
    assert compute({**INPUTS, "supplier": p["max_buy_price"]})["net"] == pytest.approx(p["target"], abs=0.02)
    assert compute({**INPUTS, "ad_pct": p["max_ad_per_sale"] / 20})["net"] == pytest.approx(p["target"], abs=0.02)


@pytest.mark.parametrize("channel", ["shopify", "amazon", "ebay", "tiktok_shop"])
def test_profit_is_zero_at_every_break_point(channel):
    inputs = {**INPUTS, "channel": channel}
    points = [p for p in analyse(inputs)["points"] if p["break_point"] is not None]
    assert points
    for point in points:
        assert compute({**inputs, point["key"]: point["break_point"]})["net"] == pytest.approx(0, abs=0.02), point["key"]


def test_losing_product_has_no_safety():
    result = analyse({**INPUTS, "supplier": 30.0})
    assert (result["safety"], result["nearest_distance"]) == ("LOW", 0.0)


def test_breakeven_units():
    assert breakeven_units(5.0, 500) == 100
    assert breakeven_units(3.0, 100) == 34
    assert breakeven_units(-1.0, 500) is None


@pytest.mark.parametrize("title,label", [
    ("Cat Window Perch", "Pet accessories"),
    ("Dogs Harness Reflective", "Pet accessories"),
    ("Delicate Carpet Runner", "General merchandise"),   # neither "cat" nor "pet"
])
def test_duty_matches_whole_words(title, label):
    assert duty.estimate(title)["label"] == label


def test_duty_depends_on_market_and_sourcing():
    assert duty.estimate("Yoga mat", "US", "china")["rate"] == pytest.approx(0.62)
    assert duty.estimate("Yoga mat", "US", "us_warehouse")["rate"] == 0
    assert duty.estimate("Yoga mat", "EU", "china")["flat_usd"] == pytest.approx(3.27)
    assert duty.estimate("Yoga mat", "US", "domestic")["mode"] == "none"


def test_price_curve_crosses_zero_at_the_break_point():
    curve = price_curve(INPUTS)
    zero = next(p["break_point"] for p in analyse(INPUTS)["points"] if p["key"] == "sell")
    assert all((p["net"] > 0) == (p["price"] > zero) for p in curve)
    assert next(p["net"] for p in curve if p["price"] == INPUTS["sell"]) == compute(INPUTS)["net"]
