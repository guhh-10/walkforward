// lint-staged configuration for the WalkForward monorepo.
//
// Function tasks are used wherever a command must run once for the whole
// project instead of once per staged file. lint-staged calls such a function
// with every staged file that matches the mask, and a command string returned
// without filenames never gets them appended, so those checks run exactly once.
//
// TypeScript is the case that matters: tsc must never be handed filenames, or
// it would check only those files and ignore the project configuration.

const path = require('node:path');

// The virtualenv lays its interpreter out differently on Windows and POSIX.
const PYTHON =
  process.platform === 'win32' ? 'backend/.venv/Scripts/python.exe' : 'backend/.venv/bin/python';

// Frontend npm scripts always run with frontend/ as their working directory,
// so the paths lint-staged gives us have to lose that prefix first.
const frontend = (script, args = []) => [`npm --prefix frontend run ${script}`, ...args].join(' ');
const toFrontend = (files) =>
  files.map((file) => path.relative('frontend', file).split(path.sep).join('/'));

// lint-staged runs the tasks in the order they are declared here and stops at
// the first failure, so the cheapest and most specific check comes first.
module.exports = {
  // Backend: format and lint in place.
  'backend/**/*.py': [
    `${PYTHON} -m ruff check --config backend/pyproject.toml --fix`,
    `${PYTHON} -m ruff format --config backend/pyproject.toml`,
  ],

  // Shape of the staged locale files only: valid JSON, no duplicate keys and a
  // key order matching the other locale. This runs before Prettier because
  // Prettier cannot even parse a broken catalog, and its syntax error is far
  // less useful than the report below.
  'frontend/src/locales/**/*.json': (files) =>
    frontend('check:locales', ['--', ...toFrontend(files)]),

  // Formatting stays with Prettier, which is allowed to rewrite a file; it may
  // never touch translation content, only whitespace and quotes.
  //
  // Markdown is deliberately left out: a documentation-only commit matches no
  // task at all, so the hook exits immediately instead of paying for Prettier.
  // `npm run format` (and the build) still cover Markdown.
  'frontend/**/*.{ts,tsx,js,jsx}': [
    'npm --prefix frontend exec -- prettier --write',
    'npm --prefix frontend exec -- oxlint',
  ],
  'frontend/**/*.{json,css}': ['npm --prefix frontend exec -- prettier --write'],

  // Localization lint, on the staged files only.
  'frontend/src/**/*.{ts,tsx,js,jsx}': (files) => frontend('lint:eslint', ['--', ...toFrontend(files)]),

  // Types: the whole project, never a file list.
  'frontend/src/**/*.{ts,tsx}': () => 'npm --prefix frontend run typecheck',

  // Catalog parity: keys cross files, so any staged change under src/ (which
  // includes locales/) checks the whole catalog. Adding a t('x') call without
  // the key is as broken as deleting a key outright.
  'frontend/src/**': () => 'npm --prefix frontend run check:i18n',
};
