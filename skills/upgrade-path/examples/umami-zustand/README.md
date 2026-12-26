# Example: replacing zustand in umami

A real run on [umami](https://github.com/umami-software/umami) at commit `71b7be54`, a public open-source analytics app. The goal: replace zustand with a small store of our own.

1. `scan` found 93 sites in 25 files, in 7 patterns ([inventory.md](inventory.md)). umami defines 8 stores with `create`, exports 6 of them under names like `useApp`, and uses only `getState`, `setState` and the store as a hook. No middleware and no `subscribe`, so a drop-in replacement only needs those four shapes.
2. [plan.md](plan.md) has 4 phases: build the store, move the two hook-local stores, move the six store modules, then clean up the callers and the dependency. `check` confirms every site belongs to a phase ([check.txt](check.txt)).
3. Before any change, the phase 2 gate fails on all 10 sites in the two hooks ([gate-2-before.txt](gate-2-before.txt)).
4. Phases 1 and 2 were done in a scratch copy ([phase-1-2.diff](phase-1-2.diff)): a 33-line `createStore` on React's `useSyncExternalStore`, and a one-line swap in each hook. The phase 2 gate then passes ([gate-2-after.txt](gate-2-after.txt)), and the phase 3 gate still lists the 67 sites in `src/store/` ([gate-3-after.txt](gate-3-after.txt)).

The scratch copy was not type-checked or tested, because that would mean installing umami's dependencies. The plan's Test lines say what each phase still needs.
