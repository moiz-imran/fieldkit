"""End-to-end check: python3 -I tests/test_scope_estimate.py"""
import subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts/scope-estimate.py"
run = lambda *a: subprocess.run([sys.executable, "-I", str(S), *a], capture_output=True, text=True)

SCOPE = """# Pet grooming bookings

Customers book a groom online.

- Customers pick a service, a groomer and a time slot
- Customers pay a deposit when they book
- Groomers see their day on a phone
- Send a reminder text the day before

```
- this line is code, not a requirement
```
- ok
"""

EST = """# Estimate

## Work items

| ID | Item | Covers | Assumption | Low | Likely | High |
|---|---|---|---|---|---|---|
| E-01 | Booking flow | S-01 | Up to 5 services, one shop | 4 | 6 | 9 |
| E-02 | Deposits | S-02 | Stripe Checkout, no refunds in v1 | 2 | 3 | 5 |
| E-03 | Groomer day view | S-03 | Web page that works on a phone, no app | 2 | 3 | 4 |

## Out of scope

- Native mobile apps

## Questions for the client

- S-04: which SMS provider do you already pay for?

## Totals

P50 TOTAL days, P80 X, P90 Y
"""

with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    (t / "scope.md").write_text(SCOPE)
    r = run("lines", "--scope", str(t / "scope.md"))
    assert r.returncode == 0 and r.stdout.count("S-0") == 4 and "S-04  line 8" in r.stdout and "code" not in r.stdout, r.stdout

    # totals: means 6.17, 3.17, 3.0 = 12.33; sd = sqrt(.83^2+.5^2+.33^2) = 1.03, so P90 = 13.6
    r = run("check", "--scope", str(t / "scope.md"), "--estimate", "/dev/null")
    assert r.returncode == 1 and "missing section: ## Work items" in r.stdout, r.stdout
    (t / "est.md").write_text(EST.replace("TOTAL days, P80 X, P90 Y", "12.3 days, P80 13.2, P90 13.6"))
    r = run("check", "--scope", str(t / "scope.md"), "--estimate", str(t / "est.md"), "--day-rate", "400")
    assert r.returncode == 0 and "3 items cover 3 of 4 scope lines; 1 parked" in r.stdout, r.stdout
    assert "P50 12.3 days, P80 13.2, P90 13.6 (sum of likely 12.0, every item at its high 18.0)" in r.stdout and "P80 5,279" in r.stdout, r.stdout

    # wrong totals, a gap, a bad range and a missing assumption all fail
    bad = (EST.replace("TOTAL days, P80 X, P90 Y", "12 days, P80 12")
              .replace("- S-04: which", "- which")
              .replace("| 2 | 3 | 5 |", "| 3 | 2 | 5 |")
              .replace("Web page that works on a phone, no app", "-")
              .replace("| S-01 |", "| S-01, S-09 |"))
    (t / "bad.md").write_text(bad)
    r = run("check", "--scope", str(t / "scope.md"), "--estimate", str(t / "bad.md"))
    for want in ("S-04 (scope line 8) is not estimated", "E-02: needs low <= likely <= high", "E-03: no assumption",
                 "E-01: S-09 is not a line in the scope", "Totals says P80 12 days; the items give",
                 "Totals must state P90"):
        assert want in r.stdout, (want, r.stdout)
    assert r.returncode == 1

    # a very wide range is a warning, not a failure
    wide = EST.replace("| 4 | 6 | 9 |", "| 1 | 6 | 20 |")
    (t / "wide.md").write_text(wide)
    r = run("check", "--scope", str(t / "scope.md"), "--estimate", str(t / "wide.md"))
    assert "warn: E-01: high is 20x low" in r.stdout, r.stdout
print("ok")
