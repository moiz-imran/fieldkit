# Plan: replace zustand in umami with our own store

umami uses only four shapes of zustand's API: `create` with a plain initial state, `getState`, `setState`, and the store as a hook with or without a selector. No middleware, no `subscribe`, no `useShallow`. So the replacement is a small `createStore` with that same shape, and callers don't need to change.

## Phase 1: Our own store
Patterns: none
Test: a unit test for each of the four shapes, plus one that a selector re-renders only when its slice changes
Done when: `src/lib/store.ts` exists and its tests pass

## Phase 2: The two hook-local stores
Files: `src/components/hooks/useGlobalState.ts`, `src/components/hooks/useModified.ts`
Patterns: `import zustand`, `create(...)`, `<store>.getState(...)`, `<store>.setState(...)`, `<store>(...)`
Test: the hooks' callers render as before; run the app test suite
Done when: gate 2 passes

## Phase 3: The store modules
Files: `src/store/*`
Patterns: `import zustand`, `create(...)`, `<store>.getState(...)`, `<store>.setState(...)`, `<store> (passed as a value)`
Test: the six `src/store/*.test.ts` suites, unchanged
Done when: gate 3 passes and no file in `src/store/` imports zustand

## Phase 4: Callers and cleanup
Patterns: `<store>(...)`, `<store>()`, `<store>.getState(...)`, `<store>.setState(...)`
Test: the full app test suite and a manual pass through settings, dashboard and replays
Done when: gate 4 passes, which also needs zustand gone from package.json
