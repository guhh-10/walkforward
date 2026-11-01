import js from '@eslint/js';
import i18next from 'eslint-plugin-i18next';
import globals from 'globals';
import tseslint from 'typescript-eslint';

/**
 * ESLint owns the localization rules for the frontend. General source linting
 * stays with Oxlint (see .oxlintrc.json) and typing with `tsc`, so this config
 * deliberately does not re-run the TypeScript style rules.
 *
 * Only files under src/ are covered, which is what the pre-commit hook feeds in.
 */
export default tseslint.config(
  { ignores: ['dist/**', 'coverage/**'] },

  {
    files: ['src/**/*.{ts,tsx,js,jsx}'],
    extends: [js.configs.recommended],
    languageOptions: {
      // The TypeScript parser is needed even for the i18n rules: JSX text can
      // only be found in a parsed tree.
      parser: tseslint.parser,
      ecmaVersion: 2023,
      sourceType: 'module',
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    plugins: { i18next },
    rules: {
      // TypeScript resolves identifiers and unused code far better than ESLint
      // can: `noUnusedLocals`/`noUnusedParameters` in tsconfig own that check,
      // and the base rules cannot tell a signature from a binding.
      'no-undef': 'off',
      'no-unused-vars': 'off',

      // Every user facing string has to live in src/locales/*.json and be read
      // through t(...), so both catalogs stay complete.
      'i18next/no-literal-string': [
        'error',
        {
          message:
            'Hardcoded string. Add the key to src/locales/en.json and src/locales/id.json, then read it with t(...).',
        },
      ],
    },
  },
);
