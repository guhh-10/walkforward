import { currentMonth, shiftMonth } from '../lib/format';
import { useI18n } from '../lib/i18n';
import { Icon } from './Icon';

const EARLIEST_MONTH = '2000-01';

const ICON_BTN =
  'grid size-9 place-items-center rounded-xl border-0 bg-transparent text-ink-muted transition-colors hover:bg-surface-low disabled:cursor-not-allowed disabled:opacity-35';

interface MonthPickerProps {
  month: string;
  onChange: (month: string) => void;
}

export function MonthPicker({ month, onChange }: MonthPickerProps) {
  const { t, format } = useI18n();
  const now = currentMonth();

  return (
    <div className="flex items-center gap-1">
      <button
        type="button"
        className={ICON_BTN}
        aria-label={t('month.previous')}
        disabled={month <= EARLIEST_MONTH}
        onClick={() => onChange(shiftMonth(month, -1))}
      >
        <Icon name="chevron_left" />
      </button>
      <span
        className="inline-flex min-w-44 items-center justify-center gap-2 rounded-xl border border-line-soft bg-surface px-3 py-1.5 font-semibold text-primary max-[720px]:min-w-0"
        aria-live="polite"
      >
        <Icon name="calendar_month" size={18} />
        {format.month(month, 'long')}
      </span>
      <button
        type="button"
        className={ICON_BTN}
        aria-label={t('month.next')}
        disabled={month >= now}
        onClick={() => onChange(shiftMonth(month, 1))}
      >
        <Icon name="chevron_right" />
      </button>
      {month !== now && (
        <button
          type="button"
          className="inline-flex items-center gap-1.5 rounded-xl border border-transparent bg-transparent px-3.5 py-1.5 text-sm font-semibold text-accent transition-colors hover:bg-surface-low"
          onClick={() => onChange(now)}
        >
          {t('month.thisMonth')}
        </button>
      )}
    </div>
  );
}
