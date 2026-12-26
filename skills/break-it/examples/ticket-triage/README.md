# Example: routing support tickets

A made-up support inbox for a task app. The feature routes each ticket to one of four queues: billing, bug, how-to or account.

1. Drafted 31 cases in [cases.jsonl](cases.jsonl): 19 normal, 7 edge, 5 adversarial.
2. The breaker pass ([attacks.jsonl](attacks.jsonl)) kept 28, fixed 1 (a ticket where billing and account were a coin toss) and dropped 2 (a near copy of another case, and "Something is wrong", which has no right label). This pass ran in a fresh context on the same model, since no second model was installed.
3. Without the breaker's verdicts the gate fails, because two cases overlap 82%. With them, it passes with 29 cases ([gate.md](out/gate.md), [eval.jsonl](out/eval.jsonl)).
4. [baseline.py](baseline.py) is a keyword router, the kind of first version an eval should catch out. It passes all 18 normal cases and 1 of 5 adversarial ones ([results.md](out/results.md)). Every ticket that names a wrong queue or carries an injected instruction fools it.

To score your own router, swap the command:

```bash
python3 -I ../../scripts/break-it.py run --cases out/eval.jsonl --cmd "python3 my_router.py" --out out
```
