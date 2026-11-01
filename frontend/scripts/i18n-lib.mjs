// Shared helpers for the localization checks.
//
// check-i18n.mjs (whole project) and check-locales.mjs (staged files) both need
// to read the same catalogs, so the parsing, flattening and line lookup live
// here instead of being duplicated.

import { readFileSync } from 'node:fs';

/** The locale every other locale is compared against. */
export const REFERENCE_LOCALE = 'en';

/** Locales that must stay in sync. */
export const LOCALES = ['en', 'id'];

/** Absolute path of the `locales/` directory, resolved from this file. */
export const LOCALES_DIR = new URL('../src/locales/', import.meta.url);

/** Turns the escaped body of a JSON string key back into plain text. */
function unescapeKey(raw) {
  return raw
    .replace(/\\u([0-9a-fA-F]{4})/g, (_, hex) => String.fromCharCode(parseInt(hex, 16)))
    .replace(/\\(.)/g, '$1');
}

/**
 * Walks the raw catalog text and returns the line of every leaf path, plus the
 * paths that are declared more than once (JSON.parse silently keeps the last
 * one, so they have to be found in the source text).
 *
 * The catalogs are Prettier-formatted, so there is one key per line and the
 * indentation grows by a constant step per level: remembering the key seen at
 * each depth is enough to rebuild the dotted path of a leaf. The depth of the
 * first key found is taken as level 0, which keeps the maths independent of
 * whether the file is indented with two spaces or four.
 */
export function scanCatalog(text) {
  const stack = [];
  const lines = new Map();
  const duplicates = new Map();
  let baseIndent;
  const raw = text.split(/\r?\n/);
  for (let index = 0; index < raw.length; index += 1) {
    const match = /^(\s*)"((?:[^"\\]|\\.)*)"\s*:\s*(.*)$/.exec(raw[index]);
    if (!match) continue;
    const indent = match[1].length;
    if (baseIndent === undefined) baseIndent = indent;
    const depth = Math.floor((indent - baseIndent) / 2);
    stack.length = depth;
    stack[depth] = unescapeKey(match[2]);
    if (match[3].startsWith('{')) continue;
    const path = stack.join('.');
    if (lines.has(path)) duplicates.set(path, index + 1);
    lines.set(path, index + 1);
  }
  return { lines, duplicates };
}

/** Maps every leaf path to the 1-based line that declares it. */
export function indexLeafLines(text) {
  return scanCatalog(text).lines;
}

/** CLDR plural categories, the only keys a plural message object may have. */
const PLURAL_CATEGORIES = new Set(['zero', 'one', 'two', 'few', 'many', 'other']);

/**
 * Paths that hold a plural message (`{ one, other }`) rather than a single
 * string. Callers pass these to `t()` without the category suffix, so they are
 * valid translation keys even though they are not leaves.
 */
export function pluralGroups(node, prefix = '', out = new Set()) {
  for (const [key, value] of Object.entries(node)) {
    const path = prefix === '' ? key : `${prefix}.${key}`;
    if (value === null || typeof value !== 'object') continue;
    if (Object.keys(value).every((category) => PLURAL_CATEGORIES.has(category))) out.add(path);
    pluralGroups(value, path, out);
  }
  return out;
}

/** Flattens a nested catalog to `Map<'nav.settings', 'Settings'>`, keeping order. */
export function flatten(node, prefix = '', out = new Map()) {
  for (const [key, value] of Object.entries(node)) {
    const path = prefix === '' ? key : `${prefix}.${key}`;
    if (value !== null && typeof value === 'object') {
      flatten(value, path, out);
    } else {
      out.set(path, value);
    }
  }
  return out;
}

/** Reads one catalog file into its raw text, parsed JSON, leaves and line index. */
export function readCatalog(file) {
  const text = readFileSync(file, 'utf8');
  return {
    file,
    text,
    data: JSON.parse(text),
    leaves: flatten(JSON.parse(text)),
    lines: indexLeafLines(text),
  };
}

/** Extracts the sorted, de-duplicated `{{name}}` placeholders of a message. */
export function placeholders(value) {
  const found = String(value).match(/\{\{\s*(\w+)\s*\}\}/g) ?? [];
  return [...new Set(found.map((name) => name.replace(/[{}]/g, '').trim()))].sort();
}
