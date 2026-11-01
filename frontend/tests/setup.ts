import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// Unmount anything a test rendered, so the DOM does not leak between tests.
// Also drop the saved language, so every test starts from the English default.
afterEach(() => {
  cleanup();
  window.localStorage.clear();
});
