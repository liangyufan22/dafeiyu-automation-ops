"""Standalone scheduler, health watch, disk guard and token budget/guard."""
from __future__ import annotations

import argparse
import json
import shutil
import time
from dataclasses import dataclass, field


@dataclass
class TokenBudget:
    daily_total: int = 0
    used: int = 0
    max_prompt_chars: int = 655360

    def allow(self, tokens: int, prompt_chars: int = 0) -> tuple[bool, str]:
        if prompt_chars > self.max_prompt_chars:
            return False, "prompt_too_long"
        if self.daily_total and self.used + tokens > self.daily_total:
            return False, "daily_budget_exceeded"
        return True, "ok"

    def record(self, tokens: int) -> None:
        self.used += max(0, tokens)


@dataclass
class TokenGuard:
    enabled: bool = False
    window_minutes: int = 10
    max_tokens_per_window: int = 1_500_000
    max_calls_per_window: int = 600
    events: list[tuple[float, int]] = field(default_factory=list)

    def allow(self, tokens: int, now: float | None = None) -> tuple[bool, str]:
        if not self.enabled:
            return True, "disabled"
        now = time.time() if now is None else now
        cutoff = now - self.window_minutes * 60
        self.events = [(t, n) for t, n in self.events if t >= cutoff]
        if sum(n for _, n in self.events) + tokens > self.max_tokens_per_window:
            return False, "window_tokens_exceeded"
        if len(self.events) + 1 > self.max_calls_per_window:
            return False, "window_calls_exceeded"
        return True, "ok"

    def record(self, tokens: int, now: float | None = None) -> None:
        self.events.append((time.time() if now is None else now, tokens))


@dataclass
class Scheduler:
    tasks: dict = field(default_factory=dict)

    def add(self, name: str, interval: float, fn) -> None:
        self.tasks[name] = {"interval": interval, "fn": fn, "last": 0.0}

    def run_due(self, now: float | None = None) -> list[str]:
        now = time.time() if now is None else now
        ran = []
        for name, t in self.tasks.items():
            if now - t["last"] >= t["interval"]:
                t["last"] = now
                t["fn"]()
                ran.append(name)
        return ran


def health_report(disk_min_gb: float = 2.0, stale_errors: int = 0, stale_fails: int = 3) -> dict:
    usage = shutil.disk_usage(".")
    free_gb = usage.free / (1024 ** 3)
    issues = []
    if free_gb < disk_min_gb:
        issues.append("disk_low")
    if stale_errors >= stale_fails:
        issues.append("repeated_failures")
    return {"ok": not issues, "free_gb": round(free_gb, 2), "issues": issues}


def demo() -> None:
    budget = TokenBudget(daily_total=100)
    print("budget allow 60:", budget.allow(60), "allow 50:", budget.allow(50))
    guard = TokenGuard(enabled=True, max_tokens_per_window=100)
    print("guard 80:", guard.allow(80, now=1000.0), "guard 30:", guard.allow(30, now=1000.0))
    s = Scheduler(); hits = []
    s.add("mem", 60, lambda: hits.append("mem"))
    print("run at 100:", s.run_due(100), "run at 120:", s.run_due(120), "hits:", hits)
    print("health:", health_report(disk_min_gb=0.001))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="dafeiyu automation ops")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("health")
    sub.add_parser("demo")
    args = ap.parse_args(argv)
    if args.cmd == "health":
        print(json.dumps(health_report(), ensure_ascii=False, indent=2))
    else:
        demo()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
