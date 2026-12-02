import { DEFAULT_CURRENCY } from '../config';

/** Locale-aware formatters. Built once per language and shared through the i18n provider. */
export interface Formatters {
  currency: (value: number) => string;
  signed: (value: number) => string;
  compact: (value: number) => string;
  percent: (value: number, digits?: number) => string;
  currencyFit: (value: number, maxChars: number) => string;
  month: (month: string, style?: 'long' | 'short') => string;
  date: (iso: string) => string;
  dateTime: (iso: string) => string;
  /** Short weekday name for an ISO date, e.g. "Mon". */
  weekday: (iso: string) => string;
}

/**
 * Builds the date and number formatters for a locale and workspace currency.
 * Both change together: the numerals/dates follow `locale`, the money symbol
 * follows `currency` (workspace setting, USD by default).
 */
export function createFormatters(locale: string, currency: string = DEFAULT_CURRENCY): Formatters {
  const currencyFormat = new Intl.NumberFormat(locale, {
    style: 'currency',
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
  const compactFormat = new Intl.NumberFormat(locale, {
    notation: 'compact',
    maximumFractionDigits: 1,
  });
  const compactCurrencyFormat = new Intl.NumberFormat(locale, {
    style: 'currency',
    currency,
    notation: 'compact',
    maximumFractionDigits: 1,
  });
  const percentFormats = new Map<number, Intl.NumberFormat>();
  const monthLong = new Intl.DateTimeFormat(locale, { month: 'long', year: 'numeric' });
  const monthShort = new Intl.DateTimeFormat(locale, { month: 'short' });
  const dateTimeFormat = new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
  const dayFormat = new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
  const weekdayFormat = new Intl.DateTimeFormat(locale, { weekday: 'short' });

  return {
    currency: (value) => currencyFormat.format(value),
    /** "+$1,000" / "-$1,000"; zero has no sign. */
    signed: (value) => {
      const sign = value > 0 ? '+' : value < 0 ? '-' : '';
      return `${sign}${currencyFormat.format(Math.abs(value))}`;
    },
    compact: (value) => compactFormat.format(value),
    /** Locale-aware percentage from a 0-100 value, e.g. 89.5 -> "89.5%". */
    percent: (value, digits = 1) => {
      let format = percentFormats.get(digits);
      if (!format) {
        format = new Intl.NumberFormat(locale, {
          style: 'percent',
          minimumFractionDigits: digits,
          maximumFractionDigits: digits,
        });
        percentFormats.set(digits, format);
      }
      return format.format(value / 100);
    },
    /** Full currency string, or a compact one when it would exceed maxChars. */
    currencyFit: (value, maxChars) => {
      const full = currencyFormat.format(value);
      return full.length <= maxChars ? full : compactCurrencyFormat.format(value);
    },
    month: (month, style = 'long') => {
      const { year, mon } = parseMonth(month);
      return (style === 'long' ? monthLong : monthShort).format(new Date(year, mon - 1, 1));
    },
    /** Formats 'YYYY-MM-DD' without shifting across time zones. */
    date: (iso) => {
      const [year, mon, day] = iso.split('-').map(Number);
      return dayFormat.format(new Date(year, mon - 1, day));
    },
    /** Formats a UTC timestamp from the API (sent without a time zone) in local time. */
    dateTime: (iso) =>
      dateTimeFormat.format(new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`)),
    weekday: (iso) => {
      const [year, mon, day] = iso.split('-').map(Number);
      return weekdayFormat.format(new Date(year, mon - 1, day));
    },
  };
}

// ---------- months ('YYYY-MM') ----------
function parseMonth(month: string): { year: number; mon: number } {
  const [year, mon] = month.split('-').map(Number);
  return { year, mon };
}

export function currentMonth(now: Date = new Date()): string {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

export function shiftMonth(month: string, delta: number): string {
  const { year, mon } = parseMonth(month);
  const index = year * 12 + (mon - 1) + delta;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, '0')}`;
}
