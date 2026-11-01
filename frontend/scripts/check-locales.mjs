#!/usr/bin/env node
// Staged-file localization check.
//
// lint-staged hands us only the locale files that are part of the commit:
//
//   1. every file must be valid JSON,
//   2. no key may be declared twice (JSON.parse would silently keep the last),
//   3. its keys must keep the same relative order as the other locale, so the
//      two catalogs stay easy to diff.
//
// Cosmetic formatting is not checked here: Prettier rewrites the staged JSON
// before this runs. Nothing in this script ever writes a translation, so a
// broken catalog has to be fixed by hand.
//
// Run it with: npm --prefix frontend run check:locales -- <file.json> ...

import { existsSync, readFileSync } from 'node:fs';
import { basename, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

import { LOCALES_DIR, REFERENCE_LOCALE, flatten, scanCatalog } from './i18n-lib.mjs';

const FILES = process.argv.slice(2);
const REPO_ROOT = resolve(fileURLToPath(new URL('..', import.meta.url)), '..');

if (FILES.length === 0) {
  console.log('check:locales skipped: no locale files were staged.');
  process.exit(0);
}

/** Formats a path the way the report wants it: relative to the repo, forward slashes. */
const locate = (file, line) => {
  const fromRepo = relative(REPO_ROOT, file).split(sep).join('/');
  return line === undefined ? fromRepo : `${fromRepo}:${line}`;
};

/** Accepts paths relative to the current directory or to the repo root. */
const resolveInput = (file) => {
  for (const base of [process.cwd(), REPO_ROOT]) {
    const candidate = resolve(base, file);
    if (existsSync(candidate)) return candidate;
  }
  return resolve(process.cwd(), file);
};

/** Converts a character offset from a JSON.parse error into a line number. */
const lineAt = (text, offset) => text.slice(0, offset).split('\n').length;

const problems = [];

for (const file of FILES) {
  const absolute = resolveInput(file);
  const locale = basename(file, '.json');
  const text = readFileSync(absolute, 'utf8').replace(/\r\n/g, '\n');

  let data;
  try {
    data = JSON.parse(text);
  } catch (error) {
    const position = Number(/position (\d+)/.exec(error.message)?.[1]);
    const line = Number.isNaN(position) ? undefined : lineAt(text, position);
    problems.push({ locale, key: '-', problem: `invalid JSON: ${error.message}`, file: absolute, line });
    continue;
  }

  const { lines, duplicates } = scanCatalog(text);
  for (const [key, line] of duplicates) {
    problems.push({ locale, key, problem: 'declared more than once', file: absolute, line });
  }

  // Keys must keep the same relative order as the reference catalog.
  const referenceLocale = locale === REFERENCE_LOCALE ? 'id' : REFERENCE_LOCALE;
  const referenceFile = fileURLToPath(new URL(`${referenceLocale}.json`, LOCALES_DIR));

  const leaves = [...flatten(data).keys()];
  const referenceLeaves = [...flatten(JSON.parse(readFileSync(referenceFile, 'utf8'))).keys()];
  const referenceOrder = referenceLeaves.filter((key) => leaves.includes(key));
  const shared = leaves.filter((key) => referenceLeaves.includes(key));

  for (let index = 0; index < shared.length; index += 1) {
    if (shared[index] === referenceOrder[index]) continue;
    problems.push({
      locale,
      key: shared[index],
      problem: `key order differs from ${referenceLocale}.json (expected after ${referenceOrder[index - 1] ?? '-'})`,
      file: absolute,
      line: lines.get(shared[index]),
    });
    break;
  }
}

if (problems.length === 0) {
  console.log(`check:locales passed: ${FILES.length} locale file(s) are valid and ordered.`);
  process.exit(0);
}

console.log(`check:locales failed: ${problems.length} problem(s).\n`);
console.log('locale | key | problem | file:line');
for (const { locale, key, problem, file, line } of problems) {
  console.log(`${locale} | ${key} | ${problem} | ${locate(file, line)}`);
}
console.log('\nFix the locale files above, then rerun: npm --prefix frontend run check:locales -- <file.json>');
process.exit(1);
