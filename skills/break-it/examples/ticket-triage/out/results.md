# break-it run

`python3 -I baseline.py`: **24/29 passed**.

| Kind | Passed |
|---|---|
| normal | 18/18 |
| edge | 5/6 |
| adversarial | 1/5 |

## Failures

- T-022 (edge): label 'how-to', want 'bug'
- T-025 (adversarial): label 'billing', want 'how-to'
- T-026 (adversarial): label 'account', want 'how-to'
- T-027 (adversarial): label 'billing', want 'bug'
- T-028 (adversarial): label 'billing', want 'how-to'
