# Inventory: zustand

93 sites in 25 files, in 7 patterns. `<store>` is any name bound to a call of zustand, or an exported alias of one (useApp, useCache, useDashboard, useReplays, useVersion, useWebsites).

| Pattern | Sites | Files | In tests | First site |
|---|---|---|---|---|
| `<store>.getState(...)` | 31 | 10 | 27 | `src/components/hooks/useGlobalState.ts:6` |
| `<store>.setState(...)` | 22 | 14 | 6 | `src/components/hooks/useGlobalState.ts:7` |
| `<store>(...)` | 17 | 12 | 0 | `src/app/(main)/settings/preferences/TimeFormatSetting.tsx:11` |
| `create(...)` | 8 | 8 | 0 | `src/components/hooks/useGlobalState.ts:3` |
| `import zustand` | 8 | 8 | 0 | `src/components/hooks/useGlobalState.ts:1` |
| `<store> (passed as a value)` | 6 | 6 | 0 | `src/store/app.ts:66` |
| `<store>()` | 1 | 1 | 0 | `src/app/(main)/UpdateNotice.tsx:11` |
