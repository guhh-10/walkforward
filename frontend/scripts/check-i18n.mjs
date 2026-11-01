#!/usr/bin/env node
// Whole-project localization check.
//
//   1. en.json and id.json must declare exactly the same keys, in the same order.
//   2. Every message must use the same `{{placeholders}}` in both locales.
//   3. Every literal key passed to `t('...')` anywhere under src/ must exist.
//
// Keys cross files, so the whole catalog is checked on every run instead of a
// single staged file. Exits non-zero and prints one `locale | key | problem |
// file:line` line per problem.
//
// Run it with: npm --prefix frontend run check:i18n

import { fileURLToPath } from 'node:url';
import { readdirSync, readFileSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

import {
  LOCALES,
  LOCALES_DIR,
  REFERENCE_LOCALE,
  placeholders,
  pluralGroups,
  readCatalog,
} from './i18n-lib.mjs';

const FRONTEND_ROOT = fileURLToPath(new URL('..', import.meta.url));
const SRC_ROOT = join(FRONTEND_ROOT, 'src');
const SOURCE_EXTENSIONS = ['.ts', '.tsx', '.js', '.jsx'];

/** Problems are collected first so the whole report can be printed at once. */
const problems = [];
const report = (locale, key, problem, file, line) => {
  problems.push({ locale, key, problem, file, line });
};

/** `file:line` as printed in the report, relative to the repository root. */
const locate = (file, line) => {
  const fromRepo = relative(join(FRONTEND_ROOT, '..'), file).split(sep).join('/');
  return line === undefined ? fromRepo : `${fromRepo}:${line}`;
};

// ---------------------------------------------------------------------------
// 1. Load both catalogs
// ---------------------------------------------------------------------------

const catalogs = new Map();
for (const locale of LOCALES) {
  const file = fileURLToPath(new URL(`${locale}.json`, LOCALES_DIR));
  try {
    catalogs.set(locale, readCatalog(file));
  } catch (error) {
    report(locale, '-', `unreadable catalog: ${error.message}`, file);
  }
}

if (catalogs.size === LOCALES.length) {
  const reference = catalogs.get(REFERENCE_LOCALE);

  // -------------------------------------------------------------------------
  // 2. Key parity, key order and placeholder parity
  // -------------------------------------------------------------------------

  for (const locale of LOCALES) {
    const catalog = catalogs.get(locale);

    for (const [key, value] of catalog.leaves) {
      if (typeof value !== 'string') {
        report(locale, key, `message is ${typeof value}, expected a string`, catalog.file, catalog.lines.get(key));
      }
    }

    for (const [key, line] of reference.lines) {
      if (!catalog.leaves.has(key)) {
        report(locale, key, `missing in ${locale}.json`, catalog.file, line);
      }
    }

    for (const [key, line] of catalog.lines) {
      if (!reference.leaves.has(key)) {
        report(locale, key, `not declared in ${REFERENCE_LOCALE}.json`, catalog.file, line);
      }
    }

    // Keys present in both catalogs must also appear in the same order, so the
    // two files stay easy to diff.
    const shared = [...catalog.leaves.keys()].filter((key) => reference.leaves.has(key));
    const expectedOrder = [...reference.leaves.keys()].filter((key) => catalog.leaves.has(key));
    for (let index = 0; index < shared.length; index += 1) {
      if (shared[index] !== expectedOrder[index]) {
        report(
          locale,
          shared[index],
          `key order differs from ${REFERENCE_LOCALE}.json (expected after ${expectedOrder[index - 1] ?? '-'})`,
          catalog.file,
          catalog.lines.get(shared[index]),
        );
        break;
      }
    }

    for (const [key, value] of catalog.leaves) {
      const referenceValue = reference.leaves.get(key);
      if (typeof value !== 'string' || typeof referenceValue !== 'string') continue;
      const mine = placeholders(value);
      const theirs = placeholders(referenceValue);
      if (mine.join(',') !== theirs.join(',')) {
        const describe = (names) => (names.length === 0 ? 'none' : names.map((n) => `{{${n}}}`).join(', '));
        report(
          locale,
          key,
          `placeholder mismatch: ${REFERENCE_LOCALE}.json uses ${describe(theirs)}, ${locale}.json uses ${describe(mine)}`,
          catalog.file,
          catalog.lines.get(key),
        );
      }
    }
  }

  // -------------------------------------------------------------------------
  // 3. Every `t('...')` key used in src/ must exist
  // -------------------------------------------------------------------------

  /** Matches `t('key')`, `t("key")` and `t(`key`)` (no interpolation). */
  const TRANSLATION_CALL = /\bt\(\s*(?:'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)"|`([^`$\\]*)`)/g;

  /** Plural messages are addressed by their group path, without `one`/`other`. */
  const plurals = pluralGroups(reference.data);

  const sourceFiles = [];
  const collect = (directory) => {
    for (const entry of readdirSync(directory, { withFileTypes: true })) {
      const path = join(directory, entry.name);
      if (entry.isDirectory()) collect(path);
      else if (SOURCE_EXTENSIONS.includes(path.slice(path.lastIndexOf('.')))) sourceFiles.push(path);
    }
    return sourceFiles;
  };

  for (const file of collect(SRC_ROOT)) {
    const text = readFileSync(file, 'utf8');
    for (const match of text.matchAll(TRANSLATION_CALL)) {
      const key = match[1] ?? match[2] ?? match[3];
      if (!key || key === '') continue;
      if (reference.leaves.has(key) || plurals.has(key)) continue;
      const line = text.slice(0, match.index).split('\n').length;
      report(REFERENCE_LOCALE, key, `used in src/ but not declared in ${REFERENCE_LOCALE}.json`, file, line);
    }
  }
}

// ---------------------------------------------------------------------------
// Report
// ---------------------------------------------------------------------------

if (problems.length === 0) {
  const reference = catalogs.get(REFERENCE_LOCALE);
  console.log(`check:i18n passed: ${reference.leaves.size} keys across ${LOCALES.length} locales are in sync.`);
  process.exit(0);
}

console.log(`check:i18n failed: ${problems.length} problem(s).\n`);
console.log('locale | key | problem | file:line');
for (const { locale, key, problem, file, line } of problems) {
  console.log(`${locale} | ${key} | ${problem} | ${locate(file, line)}`);
}
console.log('\nFix the keys above, then rerun: npm --prefix frontend run check:i18n');
process.exit(1);
