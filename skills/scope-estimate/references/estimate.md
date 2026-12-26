# Estimate template

```markdown
# <Client>: <project> estimate

Days are one engineer's working days. Each item has a low, likely and high.

## Work items

| ID | Item | Covers | Assumption | Low | Likely | High |
|---|---|---|---|---|---|---|
| E-01 | <what gets built> | S-01, S-02 | <what this number assumes> | 3 | 5 | 8 |
| E-02 | Setup, QA and launch | shared | <environments, who tests, launch plan> | 3 | 4 | 6 |

## Out of scope

- <thing>, or S-07: <the part of it you won't build>

## Questions for the client

- S-04: <question>? <how the answer moves the estimate>

## Totals

P50 <n> days, P80 <n>, P90 <n>.
```

- IDs are `E-01`, `E-02` and so on, and each is used once.
- Covers names scope lines as `S-01`, or says `shared`.
- Low, likely and high are numbers of days, with low above 0 and low <= likely <= high.
- Totals copies the three numbers that `check` prints.
