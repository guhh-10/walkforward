# WalkForward — Frontend

React + TypeScript + Vite client for the WalkForward personal finance tracker. It
talks to the FastAPI backend in `../backend` and uses hash routing
(`#overview`, `#transactions`, `#review`, `#forecast`, `#model`, `#settings`).

## Getting started

```bash
npm install
npm run dev        # dev server on http://localhost:5173
```

The app expects the backend API to be running. The top bar shows an
"API connected" status once it can reach the API.

## Scripts

| Script                    | Purpose                                                                 |
| ------------------------- | ----------------------------------------------------------------------- |
| `npm run dev`             | Start the Vite dev server.                                              |
| `npm run build`           | `check:i18n` + `lint` + `typecheck`, then build for production.          |
| `npm run preview`         | Serve the production build locally.                                     |
| `npm run test`            | Run the Vitest suite once.                                              |
| `npm run lint`            | Run Oxlint.                                                             |
| `npm run lint:eslint`     | Run ESLint, which owns the localization rules (`i18next/no-literal-string`). |
| `npm run typecheck`       | Type-check both TS projects (`tsc --noEmit`, incremental).               |
| `npm run check:i18n`      | Verify the `en`/`id` catalogs are in sync and that every `t('…')` key exists. |
| `npm run check:locales`   | Validate staged locale files (valid JSON, no duplicates, stable order).  |
| `npm run format`          | Format with Prettier.                                                   |
| `npm run format:check`    | Verify formatting without writing.                                      |

## Structure

- `src/api/` — typed API client and hooks (`useApi`, `useCategories`, …).
- `src/components/` — shared UI (layout, sidebar, tables, drawer, badges).
- `src/pages/` — one component per route.
- `src/lib/` — routing, i18n, and date/number formatting helpers.
- `src/locales/` — translation catalogs (`en.json`, `id.json`).
- `tests/` — Vitest + React Testing Library suites.

## Localization

The UI ships in English (default) and Indonesian. Strings live in
`src/locales/en.json` and `src/locales/id.json` under namespaced keys
(`transactions.title`, `nav.settings`, …). The active language is stored in
`localStorage` under `walkforward.lang`; the browser language is never
auto-detected, so a fresh profile always loads in English. Dates and numbers
follow the active locale, while the currency stays IDR.

To add a string: add the key to `en.json`, mirror it in `id.json`, and read it
with the `useT()` hook.

## Git hooks

Husky installs the hooks automatically from the `prepare` script, so a fresh
clone only needs `npm install`. They are a fast first line of defence; CI and
`npm run build` repeat the same checks as the final backstop.

The **pre-commit** hook runs [lint-staged](../lint-staged.config.cjs), which:

| Staged files                     | Check                                                          | Scope     |
| -------------------------------- | -------------------------------------------------------------- | --------- |
| `src/**/*.{ts,tsx,js,jsx}`       | ESLint `--max-warnings=0` incl. `i18next/no-literal-string`     | staged    |
| `src/**/*.{ts,tsx}`              | `tsc --noEmit`                                                  | project   |
| anything under `src/`            | `check:i18n` (keys cross files)                                 | project   |
| `src/locales/**/*.json`          | `check:locales` (valid JSON, no duplicate keys, stable order)    | staged    |

It only runs when a staged file matches one of those masks, so a docs-only
commit finishes immediately. Formatting fixes are applied in place, but the
hook never writes translation content: it will not invent placeholder
`id.json` entries.

The **pre-push** hook runs the full `npm run build`.

Run any check by hand the same way the hook does:

```bash
npm run check:i18n
npm run check:locales -- src/locales/en.json
npm run lint:eslint
npm run typecheck
```

`git commit --no-verify` (and `git push --no-verify`) are for emergencies
only. They skip the hook, not the checks: CI and the build will still fail on
the same problems.

## Styling

Tailwind CSS v4 via `@tailwindcss/vite`. Design tokens live in `@theme` and
shared component classes (`.card`, `.btn`, `.txn-row`, `.scroll-slim`, …) live
under `@layer components` in `src/index.css`.
