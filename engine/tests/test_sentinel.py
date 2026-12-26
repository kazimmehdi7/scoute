"""Margin Sentinel: threat levels come only from the product's own numbers."""
import unittest

from app.engine.profit import net_exact
from app.engine.sentinel import breakeven_price, health

INPUTS = {"sell": 34.99, "supplier": 8.50, "ship": 4.00, "duty_rate": 0.075, "flat_duty": 0.0, "broker": 1.00,
          "channel": "shopify", "ad_pct": 0.20, "return_rate": 0.03, "buffer_pct": 0.05, "target_pct": 0.15}


class TestSentinel(unittest.TestCase):
    def test_planned_budget_is_used_and_disclosed_until_a_real_cpa_is_entered(self):
        planned = health(INPUTS)
        self.assertFalse(planned["cpa_reported"])
        self.assertEqual(planned["cpa"], 7.0)   # 20% of $34.99
        self.assertTrue(any("real ad cost" in r for r in planned["recommendations"]))
        self.assertTrue(health(INPUTS, 7.0)["cpa_reported"])

    def test_headroom_is_what_ads_can_still_absorb(self):
        h = health(INPUTS, 5.0)
        self.assertAlmostEqual(h["headroom"], h["max_cpa"] - 5.0, places=2)
        # Paying exactly the maximum leaves exactly the target profit
        at_max = health(INPUTS, h["max_cpa"])
        self.assertAlmostEqual(at_max["net_profit"], 34.99 * 0.15, delta=0.02)

    def test_levels_worsen_as_ad_cost_rises(self):
        self.assertEqual(health(INPUTS, 3.0)["threat_level"], "THRIVING")
        self.assertEqual(health(INPUTS, 15.0)["threat_level"], "WARNING")
        self.assertEqual(health(INPUTS, 25.0)["threat_level"], "CRITICAL")

    def test_losing_product_gets_a_working_breakeven_price(self):
        h = health(INPUTS, 25.0)
        self.assertLess(h["net_profit"], 0)
        self.assertIn("break even", h["recommendations"][0])
        price = breakeven_price(INPUTS)
        self.assertAlmostEqual(net_exact({**INPUTS, "sell": price}), 0.0, places=1)

    def test_same_numbers_always_give_the_same_answer(self):
        self.assertEqual(health(INPUTS, 9.0), health(INPUTS, 9.0))
