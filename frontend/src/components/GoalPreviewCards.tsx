import type { GoalPreviewItem, GoalsPreview } from '../api/types';
import { useI18n } from '../lib/i18n';
import { Icon } from './Icon';

/** The Dashboard shows the first three goals; the rest live on `#goals`. */
const MAX_CARDS = 3;

function GoalCard({ goal }: { goal: GoalPreviewItem }) {
  const { t, format } = useI18n();
  const pct = Math.max(0, Math.min(goal.pct, 100));

  return (
    <li className="flex flex-col gap-3 rounded-2xl border border-line bg-surface p-4 shadow-sm">
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-xl border border-line bg-surface-low text-ink">
          <Icon name={goal.icon || 'flag'} size={18} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-md font-semibold text-primary">{goal.name}</p>
          <p className="text-2xs font-semibold tracking-wide text-ink-soft uppercase">
            {t(`dashboard.goals.horizon.${goal.horizon_type}`)}
          </p>
        </div>
        <span className="pill pill--neutral">{format.percent(goal.pct, 0)}</span>
      </div>

      <div
        className="h-2 w-full overflow-hidden rounded-full bg-surface-low"
        role="progressbar"
        aria-valuenow={Math.round(goal.pct)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={t('dashboard.goals.progressAria', { name: goal.name })}
      >
        <span className="block h-full rounded-full bg-accent" style={{ width: `${pct}%` }} />
      </div>

      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="num font-semibold text-primary">
          {`${format.currencyFit(goal.current, 10)} / ${format.currencyFit(goal.target, 12)}`}
        </span>
        <span className="pill pill--positive">
          {t('dashboard.goals.monthly', { amount: format.currency(goal.monthly_allocation) })}
        </span>
      </div>

      <p className="card__sub truncate">
        {goal.target_date
          ? t('dashboard.goals.targetBy', { date: format.date(goal.target_date) })
          : t('dashboard.goals.noTargetDate')}
      </p>
    </li>
  );
}

export function GoalPreviewCards({ preview }: { preview: GoalsPreview }) {
  const { t } = useI18n();
  const shown = preview.items.slice(0, MAX_CARDS);

  return (
    <section className="card flex flex-col">
      <div className="card__head items-center">
        <div className="flex items-center gap-2">
          <h2 className="card__title">{t('dashboard.goals.title')}</h2>
          <span className="pill pill--neutral">
            {t('dashboard.goals.count', { count: preview.total_count })}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <a className="btn h-9 no-underline" href="#goals">
            {t('dashboard.goals.viewAll')}
          </a>
          <a className="btn btn--primary h-9 no-underline" href="#goals">
            <Icon name="add" size={18} />
            {t('dashboard.goals.new')}
          </a>
        </div>
      </div>

      {shown.length === 0 ? (
        <div className="flex flex-col items-start gap-2 py-4">
          <Icon name="flag" size={28} className="text-ink-soft" />
          <p className="font-semibold text-primary">{t('dashboard.goals.empty')}</p>
          <p className="text-ink-muted">{t('dashboard.goals.emptyHint')}</p>
        </div>
      ) : (
        <ul className="grid grid-cols-3 gap-4 max-[900px]:grid-cols-1">
          {shown.map((goal) => (
            <GoalCard key={goal.id} goal={goal} />
          ))}
        </ul>
      )}
    </section>
  );
}
