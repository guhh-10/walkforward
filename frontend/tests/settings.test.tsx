import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import en from '../src/locales/en.json';
import id from '../src/locales/id.json';
import Settings from '../src/pages/Settings';
import { renderWithI18n } from './render';

describe('Settings language', () => {
  it('starts in English with the language set on <html>', () => {
    renderWithI18n(<Settings />);

    expect(screen.getByRole('heading', { name: en.settings.title })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: en.settings.language.section })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('en');
    expect(window.localStorage.getItem('walkforward.lang')).toBeNull();
  });

  it('switches the whole page instantly and persists it', () => {
    renderWithI18n(<Settings />);

    fireEvent.click(screen.getByRole('combobox', { name: en.settings.language.label }));
    fireEvent.click(screen.getByRole('button', { name: en.settings.language.options.id }));

    expect(screen.getByRole('heading', { name: id.settings.title })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: id.settings.language.section })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('id');
    expect(window.localStorage.getItem('walkforward.lang')).toBe('id');

    fireEvent.click(screen.getByRole('combobox', { name: id.settings.language.label }));
    fireEvent.click(screen.getByRole('button', { name: id.settings.language.options.en }));

    expect(screen.getByRole('heading', { name: en.settings.title })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('en');
    expect(window.localStorage.getItem('walkforward.lang')).toBe('en');
  });
});
