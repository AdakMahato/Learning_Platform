"""Tiny shared check-runner for the Arc 7 test files (same `python -m
components.compiler_construction.<file>` convention every earlier arc uses)."""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


class Checker:
    def __init__(self, title: str):
        self.title = title
        self.total = 0
        self.failures: list[str] = []

    def check(self, name: str, condition: bool, detail: str = "") -> None:
        self.total += 1
        if not condition:
            self.failures.append(name)
            print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))

    def finish(self) -> None:
        print(f"\n{self.total - len(self.failures)}/{self.total} checks passed.")
        if self.failures:
            print(f"\n{len(self.failures)} FAILURES:")
            for f in self.failures:
                print("  ", f)
            sys.exit(1)
