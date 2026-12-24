import unittest
import dafeiyu_automation_ops as mod


class AutomationOpsTest(unittest.TestCase):
    def test_token_budget(self):
        b = mod.TokenBudget(daily_total=100)
        self.assertTrue(b.allow(60)[0])
        self.assertEqual(b.allow(150)[1], "daily_budget_exceeded")
        self.assertEqual(b.allow(1, prompt_chars=10**9)[1], "prompt_too_long")

    def test_token_guard_window(self):
        g = mod.TokenGuard(enabled=True, max_tokens_per_window=100, window_minutes=10)
        self.assertTrue(g.allow(80, now=1000.0)[0])
        g.record(80, now=1000.0)
        self.assertEqual(g.allow(30, now=1001.0)[1], "window_tokens_exceeded")
        self.assertTrue(g.allow(30, now=2000.0)[0])

    def test_scheduler_and_health(self):
        s = mod.Scheduler(); calls = []
        s.add("a", 10, lambda: calls.append(1))
        self.assertEqual(s.run_due(100.0), ["a"])
        self.assertEqual(s.run_due(105.0), [])
        self.assertEqual(s.run_due(111.0), ["a"])
        h = mod.health_report(disk_min_gb=0.001)
        self.assertTrue(h["ok"])


if __name__ == "__main__":
    unittest.main()
