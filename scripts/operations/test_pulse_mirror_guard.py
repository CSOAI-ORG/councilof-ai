"""Unit tests for scripts/operations/pulse_mirror_guard.py."""
from __future__ import annotations

import unittest
from scripts.operations.pulse_mirror_guard import evaluate_pulse_tail


class TestPulseMirrorGuard(unittest.TestCase):
    def test_valid_34_axis_pulse_passes(self) -> None:
        row = {"board": {"measured": 34, "slots": 34}}
        res = evaluate_pulse_tail({"latest": row}, row)
        self.assertTrue(res["ok"])
        self.assertEqual(res["exit_code"], 0)

    def test_empty_board_or_http_402_zero_providers_exits_2(self) -> None:
        empty_board = {"board": {"measured": 0, "slots": 34}}
        r1 = evaluate_pulse_tail({"latest": empty_board}, empty_board)
        self.assertFalse(r1["ok"])
        self.assertEqual(r1["exit_code"], 2)

        http_402_sweep = {"board": {"measured": 34, "slots": 34}, "sweep": {"parsed_providers": 0, "http_402": 4}}
        r2 = evaluate_pulse_tail({"latest": http_402_sweep}, http_402_sweep)
        self.assertFalse(r2["ok"])
        self.assertEqual(r2["exit_code"], 2)


if __name__ == "__main__":
    unittest.main()
