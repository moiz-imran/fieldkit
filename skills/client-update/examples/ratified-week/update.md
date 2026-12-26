# ratified: week of December 19

ratified is now on npm, so a team can try it with one command. Nothing is waiting on you this week.

## Shipped

- **Install in one step.** `npx ratified` sets up the workflow in any repo ([#23](https://github.com/moiz-imran/ratified/pull/23)), released as [v0.1.0](https://github.com/moiz-imran/ratified/releases/tag/v0.1.0) and then [v0.2.0](https://github.com/moiz-imran/ratified/releases/tag/v0.2.0).
- **A demo you can run.** `npx ratified demo` shows the push gate stopping fake agents, with no setup ([#28](https://github.com/moiz-imran/ratified/pull/28)). It now stops cleanly on Ctrl-C ([#30](https://github.com/moiz-imran/ratified/pull/30)), and the README shows a recording of it ([#31](https://github.com/moiz-imran/ratified/pull/31)).
- **Better checks before code is written.** The eval harness was rebuilt, and plans now pass a design gate and an Ask gate before any build starts ([#17](https://github.com/moiz-imran/ratified/pull/17)).
- **Ticket View for Orca users.** Plus a check that each role's model is one Orca actually offers ([#22](https://github.com/moiz-imran/ratified/pull/22)).
- **One fix you might have hit.** On a repo whose default branch isn't `main`, like `develop`, the push gate and review scripts now work without extra flags ([#37](https://github.com/moiz-imran/ratified/pull/37)).

## Docs

- Architecture docs in arc42 form, with every claim linked to the code ([#35](https://github.com/moiz-imran/ratified/pull/35)).
- How ratified is tested ([#38](https://github.com/moiz-imran/ratified/pull/38)), and how it compares with other tools, now including OpenHands ([#33](https://github.com/moiz-imran/ratified/pull/33), [#34](https://github.com/moiz-imran/ratified/pull/34)).
- The project and repo are now called ratified everywhere ([#24](https://github.com/moiz-imran/ratified/pull/24)).
