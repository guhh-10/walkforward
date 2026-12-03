import { useEffect, useMemo, useState } from 'react';
import { addContribution, createGoal, rebalanceGoals, setAllocations } from '../api/goals';
import type { ContributionSource, Goal, GoalsResponse, HorizonType } from '../api/types';
import { Async } from '../components/Async';
import { Icon } from '../components/Icon';
import { Select } from '../components/Select';
import { useAccounts } from '../hooks/useAccounts';
import { useGoalContributions, useGoals } from '../hooks/useGoals';
import { useI18n } from '../lib/i18n';
import { useWorkspace } from '../lib/workspace';

type Filter = 'all' | 'short' | 'long';

const FILTERS: { value: Filter; labelKey: string }[] = [
  { value: 'all', labelKey: 'goals.filter.all' },
  { value: 'short', labelKey: 'goals.filter.short' },
  { value: 'long', labelKey: 'goals.filter.long' },
];

/** Composite bar / slider colours, cycled per goal so segments stay distinct. */
const BAR_COLORS = ['#0f172a', '#3b82f6', '#10b981', '#64748b', '#cbd5e1'];

/** Surplus sliders move in whole $25 steps; the API stores integer cents. */
const SLIDER_STEP_CENTS = 2500;

function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

/** The "On track (+$X/mo)" / "Behind by $X/mo" pacing badge (§4.4). */
function PacingPill({ goal }: { goal: Goal }) {
  const { t, format } = useI18n();
  if (!goal.on_track) {
    return (
      <span className="pill pill--negative">
        <span className="size-1.5 rounded-full bg-error" />
        {t('goals.pacing.behind', { amount: format.currency(Math.abs(goal.pacing_delta)) })}
      </span>
    );
  }
  return (
    <span className="pill pill--positive">
      <span className="size-1.5 rounded-full bg-secondary" />
      {goal.pacing_delta > 0
        ? t('goals.pacing.onTrackAmount', { amount: format.currency(goal.pacing_delta) })
        : t('goals.pacing.onTrack')}
    </span>
  );
}

interface GoalCardProps {
  goal: Goal;
  accountName: string | null;
  onDeposit: () => void;
  onHistory: () => void;
}

function GoalCard({ goal, accountName, onDeposit, onHistory }: GoalCardProps) {
  const { t, format } = useI18n();
  const pct = Math.max(0, Math.min(goal.pct, 100));
  const behind = !goal.on_track;

  return (
    <article className="flex flex-col justify-between rounded-xl border border-line bg-surface p-6 shadow-sm transition-shadow hover:shadow-md">
      <div>
        <div className="flex items-start gap-3">
          <span
            className={`grid size-10 shrink-0 place-items-center rounded-lg border ${
              behind
                ? 'border-negative-line bg-negative-bg text-negative'
                : 'border-accent/20 bg-accent/10 text-accent-strong'
            }`}
          >
            <Icon name={goal.icon || 'flag'} size={20} />
          </span>
          <div className="min-w-0">
            <h3 className="truncate text-md font-semibold text-primary">{goal.name}</h3>
            <span className="num text-sm text-ink-soft">
              {goal.target_date
                ? t('goals.milestones.target', { date: format.date(goal.target_date) })
                : t('goals.milestones.noTargetDate')}
            </span>
          </div>
        </div>

        <div className="mt-6">
          <div className="num flex items-baseline justify-between gap-2">
            <span className="text-3xl font-bold text-primary">
              {format.currencyFit(goal.current, 10)}
            </span>
            <span className="text-sm text-ink-muted">
              {t('goals.milestones.of', { amount: format.currencyFit(goal.target, 12) })}
            </span>
          </div>
          <div
            className="mt-2 h-2 w-full overflow-hidden rounded-full bg-surface-low"
            role="progressbar"
            aria-valuenow={Math.round(goal.pct)}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={t('goals.milestones.progressAria', { name: goal.name })}
          >
            <span
              className={`block h-full rounded-full ${
                behind ? 'bg-error' : 'bg-gradient-to-r from-secondary to-accent'
              }`}
              style={{ width: `${pct}%` }}
            />
          </div>
          <div className="mt-2.5 flex items-center justify-between gap-2">
            <span className="num text-2xs font-semibold text-primary">
              {t('goals.milestones.funded', { pct: format.percent(goal.pct, 1) })}
            </span>
            <PacingPill goal={goal} />
          </div>
        </div>

        <div className="mt-5 rounded-lg bg-surface-low p-3">
          <div className="flex items-center justify-between gap-2 py-1">
            <span className="text-sm text-ink-muted">{t('goals.milestones.account')}</span>
            <span className="truncate text-sm font-medium text-primary">
              {accountName ?? t('goals.milestones.noAccount')}
            </span>
          </div>
          <div className="flex items-center justify-between gap-2 py-1">
            <span className="text-sm text-ink-muted">{t('goals.milestones.allocation')}</span>
            <span
              className={`num text-sm font-medium ${behind ? 'text-negative' : 'text-primary'}`}
            >
              {t('goals.milestones.allocationValue', {
                amount: format.currency(goal.monthly_allocation),
              })}
            </span>
          </div>
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between gap-2 pt-1">
        <button
          type="button"
          className="cursor-pointer text-sm font-semibold text-accent-strong hover:underline"
          onClick={onDeposit}
        >
          {t('goals.milestones.adjust')}
        </button>
        <button
          type="button"
          className="cursor-pointer text-sm text-ink-muted transition-colors hover:text-primary"
          onClick={onHistory}
        >
          {t('goals.milestones.history')}
        </button>
      </div>
    </article>
  );
}

function NewGoalModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const { t } = useI18n();
  const accounts = useAccounts();
  const [name, setName] = useState('');
  const [target, setTarget] = useState('');
  const [targetDate, setTargetDate] = useState('');
  const [horizon, setHorizon] = useState<HorizonType>('short');
  const [accountId, setAccountId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  async function submit() {
    if (name.trim() === '') {
      setError(t('goals.modal.error.name'));
      return;
    }
    const value = Number(target);
    if (!Number.isFinite(value) || value <= 0) {
      setError(t('goals.modal.error.target'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await createGoal({
        name: name.trim(),
        horizon_type: horizon,
        target: value,
        target_date: targetDate || null,
        account_id: accountId,
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('goals.modal.error.save'));
    } finally {
      setBusy(false);
    }
  }

  const inputClass =
    'w-full rounded-xl border border-line bg-surface-low px-3 py-2 text-base text-ink outline-none transition-colors focus:border-accent disabled:opacity-55';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40 backdrop-blur-sm"
        aria-label={t('common.close')}
        onClick={onClose}
      />
      <div
        className="relative flex w-full max-w-md flex-col gap-4 rounded-2xl border border-line bg-surface p-6 shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="goal-modal-title"
      >
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h2 id="goal-modal-title" className="text-2xl font-semibold tracking-tight text-primary">
            {t('goals.modal.title')}
          </h2>
          <button
            type="button"
            className="icon-btn"
            aria-label={t('common.close')}
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        </div>

        <div className="flex flex-col gap-4">
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('goals.modal.name')}</span>
            <input
              className={inputClass}
              type="text"
              value={name}
              disabled={busy}
              placeholder={t('goals.modal.namePlaceholder')}
              onChange={(event) => setName(event.target.value)}
            />
          </label>

          <div className="grid grid-cols-2 gap-3 max-[900px]:grid-cols-1">
            <label className="flex flex-col gap-1">
              <span className="metric__label">{t('goals.modal.target')}</span>
              <input
                className={`${inputClass} num`}
                type="number"
                min="0"
                step="0.01"
                inputMode="decimal"
                value={target}
                disabled={busy}
                onChange={(event) => setTarget(event.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="metric__label">{t('goals.modal.targetDate')}</span>
              <input
                className={`${inputClass} num`}
                type="date"
                value={targetDate}
                disabled={busy}
                onChange={(event) => setTargetDate(event.target.value)}
              />
            </label>
          </div>

          <div className="flex flex-col gap-1.5">
            <span className="metric__label">{t('goals.modal.horizon')}</span>
            <div className="grid grid-cols-2 gap-2">
              {(['short', 'long'] as HorizonType[]).map((value) => (
                <label
                  key={value}
                  className="flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface-low p-2.5 text-sm text-primary"
                >
                  <input
                    type="radio"
                    name="goal-horizon"
                    className="accent-[var(--color-accent)]"
                    checked={horizon === value}
                    disabled={busy}
                    onChange={() => setHorizon(value)}
                  />
                  {t(value === 'short' ? 'goals.modal.horizonShort' : 'goals.modal.horizonLong')}
                </label>
              ))}
            </div>
          </div>

          <Select
            label={t('goals.modal.account')}
            value={accountId ?? ''}
            disabled={busy}
            options={[
              { value: '', label: t('goals.modal.accountNone') },
              ...(accounts.data ?? []).map((account) => ({
                value: account.id,
                label: account.name,
              })),
            ]}
            onChange={(value) => setAccountId(value === '' ? null : Number(value))}
          />

          {error && (
            <p className="text-sm text-negative" role="alert">
              {error}
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 pt-1">
          <button type="button" className="btn btn--ghost h-9" onClick={onClose} disabled={busy}>
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className="btn btn--primary h-9"
            disabled={busy}
            onClick={() => void submit()}
          >
            <Icon name="add" size={18} />
            {t('goals.modal.submit')}
          </button>
        </div>
      </div>
    </div>
  );
}

function DepositDrawer({
  goal,
  onClose,
  onSaved,
}: {
  goal: Goal;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const [amount, setAmount] = useState('');
  const [date, setDate] = useState(todayIso());
  const [source, setSource] = useState<ContributionSource>('manual');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  async function submit() {
    const value = Number(amount);
    if (!Number.isFinite(value) || value <= 0) {
      setError(t('goals.deposit.error.amount'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await addContribution(goal.id, {
        amount: value,
        contribution_date: date,
        source,
        note: note.trim() || null,
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('goals.deposit.error.save'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40"
        aria-label={t('common.close')}
        onClick={onClose}
      />
      <aside
        className="animate-drawer absolute inset-y-0 right-0 flex w-full max-w-md flex-col border-l border-line-soft bg-bg shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="goal-deposit-title"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line-soft px-5 py-4">
          <div>
            <h2
              id="goal-deposit-title"
              className="text-2xl font-semibold tracking-tight text-primary"
            >
              {t('goals.deposit.title')}
            </h2>
            <p className="card__sub mt-0.5">{t('goals.deposit.subtitle', { name: goal.name })}</p>
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label={t('common.close')}
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        </header>

        <div className="flex flex-1 flex-col gap-4 overflow-y-auto px-5 py-4">
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('goals.deposit.amount')}</span>
            <input
              className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-2xl font-semibold tabular-nums text-primary outline-none transition-colors focus:border-accent disabled:opacity-55"
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={amount}
              disabled={busy}
              onChange={(event) => setAmount(event.target.value)}
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('goals.deposit.date')}</span>
            <input
              className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-base text-ink outline-none transition-colors focus:border-accent disabled:opacity-55"
              type="date"
              value={date}
              disabled={busy}
              onChange={(event) => setDate(event.target.value)}
            />
          </label>

          <div className="flex flex-col gap-1.5">
            <span className="metric__label">{t('goals.deposit.source')}</span>
            <div
              className="flex gap-1 rounded-xl bg-surface-low p-0.5"
              role="group"
              aria-label={t('goals.deposit.source')}
            >
              {(['manual', 'automated'] as ContributionSource[]).map((value) => (
                <button
                  key={value}
                  type="button"
                  className={`flex-1 cursor-pointer rounded-lg px-3 py-1 text-sm font-semibold transition-colors ${
                    source === value
                      ? 'bg-surface text-primary shadow-sm'
                      : 'text-ink-soft hover:text-ink'
                  }`}
                  aria-pressed={source === value}
                  disabled={busy}
                  onClick={() => setSource(value)}
                >
                  {t(
                    value === 'manual'
                      ? 'goals.deposit.sourceManual'
                      : 'goals.deposit.sourceAutomated',
                  )}
                </button>
              ))}
            </div>
          </div>

          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('goals.deposit.note')}</span>
            <input
              className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-base text-ink outline-none transition-colors focus:border-accent disabled:opacity-55"
              type="text"
              value={note}
              disabled={busy}
              onChange={(event) => setNote(event.target.value)}
            />
          </label>

          {error && (
            <p className="text-sm text-negative" role="alert">
              {error}
            </p>
          )}
        </div>

        <footer className="flex items-center justify-end gap-3 border-t border-line-soft px-5 py-4">
          <button type="button" className="btn btn--ghost" onClick={onClose} disabled={busy}>
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className="btn btn--primary h-9"
            disabled={busy}
            onClick={() => void submit()}
          >
            <Icon name="savings" size={18} />
            {t('goals.deposit.submit')}
          </button>
        </footer>
      </aside>
    </div>
  );
}

function HistoryDrawer({ goal, onClose }: { goal: Goal; onClose: () => void }) {
  const { t, format } = useI18n();
  const contributions = useGoalContributions(goal.id);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40"
        aria-label={t('common.close')}
        onClick={onClose}
      />
      <aside
        className="animate-drawer absolute inset-y-0 right-0 flex w-full max-w-md flex-col border-l border-line-soft bg-bg shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="goal-history-title"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line-soft px-5 py-4">
          <div>
            <h2
              id="goal-history-title"
              className="text-2xl font-semibold tracking-tight text-primary"
            >
              {t('goals.history.title')}
            </h2>
            <p className="card__sub mt-0.5">{t('goals.history.subtitle', { name: goal.name })}</p>
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label={t('common.close')}
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          <Async query={contributions} minHeight={200}>
            {(items) =>
              items.length === 0 ? (
                <p className="empty-note">{t('goals.history.empty')}</p>
              ) : (
                <ul className="flex flex-col divide-y divide-line-soft">
                  {items.map((contribution) => (
                    <li
                      key={contribution.id}
                      className="flex items-center justify-between gap-3 py-2.5"
                    >
                      <div className="flex min-w-0 flex-col">
                        <span className="num text-md font-semibold text-primary">
                          {format.currency(contribution.amount)}
                        </span>
                        <span className="text-sm text-ink-soft">
                          {format.date(contribution.contribution_date)}
                        </span>
                      </div>
                      <span className="pill pill--neutral">
                        {t(
                          contribution.source === 'automated'
                            ? 'goals.deposit.sourceAutomated'
                            : 'goals.deposit.sourceManual',
                        )}
                      </span>
                    </li>
                  ))}
                </ul>
              )
            }
          </Async>
        </div>
      </aside>
    </div>
  );
}

export default function Goals() {
  const { t, format } = useI18n();
  const { workspace } = useWorkspace();
  const goalsQuery = useGoals();
  const accounts = useAccounts();

  const [filter, setFilter] = useState<Filter>('all');
  const [creating, setCreating] = useState(false);
  const [depositGoal, setDepositGoal] = useState<Goal | null>(null);
  const [historyGoal, setHistoryGoal] = useState<Goal | null>(null);
  const [draft, setDraft] = useState<Record<number, number>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: 'positive' | 'negative'; text: string } | null>(
    null,
  );

  const surplusCents = Math.round((workspace?.monthly_surplus ?? 0) * 100);
  const data = goalsQuery.data;
  const goals = data?.goals ?? [];

  // Re-seed the slider drafts whenever the server state changes (save/rebalance).
  useEffect(() => {
    if (!goalsQuery.data) return;
    setDraft(
      Object.fromEntries(
        goalsQuery.data.goals.map((goal) => [goal.id, Math.round(goal.monthly_allocation * 100)]),
      ),
    );
  }, [goalsQuery.data]);

  const allocCents = (goal: Goal) => draft[goal.id] ?? Math.round(goal.monthly_allocation * 100);
  const allocatedCents = goals.reduce((sum, goal) => sum + allocCents(goal), 0);
  const unallocatedCents = Math.max(surplusCents - allocatedCents, 0);
  const sliderMax = Math.max(surplusCents, 1);

  const timeline = useMemo(
    () =>
      (data?.goals ?? [])
        .filter((goal) => goal.projected_completion_date !== null)
        .sort((a, b) =>
          (a.projected_completion_date as string) < (b.projected_completion_date as string)
            ? -1
            : 1,
        ),
    [data],
  );

  const behindGoal = goals.find((goal) => !goal.on_track && goal.target_date !== null) ?? null;

  function reload() {
    goalsQuery.reload();
  }

  async function saveAllocations() {
    setBusy(true);
    setMessage(null);
    try {
      await setAllocations(
        goals.map((goal) => ({ goal_id: goal.id, monthly_allocation_cents: allocCents(goal) })),
      );
      setMessage({ tone: 'positive', text: t('goals.allocation.saved') });
      reload();
    } catch {
      setMessage({ tone: 'negative', text: t('goals.allocation.saveError') });
    } finally {
      setBusy(false);
    }
  }

  async function runRebalance() {
    setBusy(true);
    setMessage(null);
    try {
      const result = await rebalanceGoals();
      if (result.changes.length === 0) {
        setMessage({ tone: 'positive', text: t('goals.allocation.rebalanceNoChange') });
      } else if (!result.feasible) {
        setMessage({ tone: 'negative', text: t('goals.allocation.rebalanceInfeasible') });
      } else {
        setMessage({ tone: 'positive', text: t('goals.allocation.rebalanced') });
      }
      reload();
    } catch {
      setMessage({ tone: 'negative', text: t('goals.allocation.saveError') });
    } finally {
      setBusy(false);
    }
  }

  const accountName = (id: number | null): string | null =>
    id === null ? null : (accounts.data?.find((account) => account.id === id)?.name ?? null);

  return (
    <div className="flex flex-col gap-4">
      <section className="hero-banner flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t('goals.title')}
          </h1>
          <p className="text-ink-muted">{t('goals.subtitle')}</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="segmented" role="group" aria-label={t('goals.filter.aria')}>
            {FILTERS.map((option) => (
              <button
                key={option.value}
                type="button"
                className={`segmented__item ${
                  filter === option.value ? 'segmented__item--active' : ''
                }`}
                aria-pressed={filter === option.value}
                onClick={() => setFilter(option.value)}
              >
                {option.value === 'all'
                  ? t(option.labelKey, { count: goals.length })
                  : t(option.labelKey)}
              </button>
            ))}
          </div>
          <button type="button" className="btn btn--primary h-9" onClick={() => setCreating(true)}>
            <Icon name="add" size={18} />
            {t('goals.new')}
          </button>
        </div>
      </section>

      <Async query={goalsQuery} minHeight={420}>
        {(loaded: GoalsResponse) => {
          const visible =
            filter === 'all'
              ? loaded.goals
              : loaded.goals.filter((goal) => goal.horizon_type === filter);
          const adjustCount = loaded.total_count - loaded.on_track_count;
          const milestone = loaded.next_milestone;

          return (
            <div className="flex flex-col gap-6">
              <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <div className="flex flex-col justify-between rounded-xl border border-line bg-gradient-to-br from-accent/10 to-white p-5 shadow-sm">
                  <div className="flex items-center justify-between">
                    <span className="text-2xs font-semibold tracking-wider text-ink-muted uppercase">
                      {t('goals.kpi.targetCapital')}
                    </span>
                    <span className="grid size-8 place-items-center rounded-full bg-accent/15 text-accent-strong">
                      <Icon name="flag" size={18} />
                    </span>
                  </div>
                  <div className="mt-4">
                    <div className="num text-3xl font-bold text-primary">
                      {format.currencyFit(loaded.total_target_capital, 14)}
                    </div>
                    <p className="mt-1 text-sm text-ink-muted">
                      {t('goals.kpi.across', { count: loaded.total_count })}
                    </p>
                  </div>
                </div>

                <div className="dark-focal flex flex-col justify-between">
                  <div className="flex items-center justify-between">
                    <span className="text-2xs font-semibold tracking-wider text-white/80 uppercase">
                      {t('goals.kpi.funded')}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-secondary/25 px-2.5 py-0.5 text-2xs font-semibold text-white">
                      <Icon name="arrow_upward" size={14} />
                      <span className="num">{format.percent(loaded.funded_pct, 1)}</span>
                    </span>
                  </div>
                  <div className="mt-4">
                    <div className="num text-3xl font-bold text-white">
                      {format.currencyFit(loaded.currently_funded, 14)}
                    </div>
                    <div className="mt-1 flex items-center gap-1.5">
                      <span className="size-1.5 rounded-full bg-secondary" />
                      <p className="num text-sm text-white/80">
                        {t('goals.kpi.monthlyTotal', {
                          amount: format.currency(loaded.monthly_allocation_total),
                        })}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="flex flex-col justify-between rounded-xl border border-line bg-gradient-to-br from-secondary/10 to-white p-5 shadow-sm">
                  <div className="flex items-center justify-between">
                    <span className="text-2xs font-semibold tracking-wider text-ink-muted uppercase">
                      {t('goals.kpi.onTrack')}
                    </span>
                    <span className="grid size-8 place-items-center rounded-full bg-secondary/15 text-positive">
                      <Icon name="check_circle" size={18} />
                    </span>
                  </div>
                  <div className="mt-4">
                    <div className="num text-3xl font-bold text-primary">
                      {t('goals.kpi.onTrackValue', {
                        onTrack: loaded.on_track_count,
                        total: loaded.total_count,
                      })}
                    </div>
                    <p
                      className={`mt-1 text-sm font-medium ${
                        adjustCount > 0 ? 'text-negative' : 'text-ink-muted'
                      }`}
                    >
                      {adjustCount > 0
                        ? t('goals.kpi.needsAdjustment', { count: adjustCount })
                        : t('goals.kpi.allOnTrack')}
                    </p>
                  </div>
                </div>

                <div className="flex flex-col justify-between rounded-xl border border-line bg-surface p-5 shadow-sm">
                  <div className="flex items-center justify-between">
                    <span className="text-2xs font-semibold tracking-wider text-ink-muted uppercase">
                      {t('goals.kpi.nextMilestone')}
                    </span>
                    <span className="grid size-8 place-items-center rounded-full bg-surface-low text-ink-muted">
                      <Icon name="event_upcoming" size={18} />
                    </span>
                  </div>
                  <div className="mt-4">
                    <div className="truncate text-md font-semibold text-primary">
                      {milestone ? milestone.name : t('goals.kpi.none')}
                    </div>
                    <p className="num mt-1 text-sm text-ink-muted">
                      {milestone?.projected_date
                        ? t('goals.kpi.nextSub', {
                            date: format.date(milestone.projected_date),
                            amount: format.currency(milestone.remaining),
                          })
                        : ''}
                    </p>
                  </div>
                </div>
              </section>

              <section>
                <div className="mb-4 flex items-center justify-between gap-3">
                  <div>
                    <h2 className="text-2xl font-semibold tracking-tight text-primary">
                      {t('goals.milestones.title')}
                    </h2>
                    <p className="text-sm text-ink-muted">{t('goals.milestones.subtitle')}</p>
                  </div>
                  <span className="num text-2xs text-ink-soft" data-testid="goals-count">
                    {t('goals.showing', {
                      shown: visible.length,
                      total: loaded.total_count,
                    })}
                  </span>
                </div>

                <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
                  {visible.map((goal) => (
                    <GoalCard
                      key={goal.id}
                      goal={goal}
                      accountName={accountName(goal.account_id)}
                      onDeposit={() => setDepositGoal(goal)}
                      onHistory={() => setHistoryGoal(goal)}
                    />
                  ))}
                  <button
                    type="button"
                    className="group flex min-h-[19rem] cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border-2 border-dashed border-ink-soft/40 bg-surface p-6 text-center transition-colors hover:border-accent hover:bg-accent/5"
                    onClick={() => setCreating(true)}
                  >
                    <span className="grid size-12 place-items-center rounded-full border border-line bg-surface text-accent-strong transition-colors group-hover:border-transparent group-hover:bg-gradient-to-r group-hover:from-primary group-hover:to-accent group-hover:text-white">
                      <Icon name="add" size={24} />
                    </span>
                    <h4 className="mt-3 text-md font-semibold text-primary">
                      {t('goals.milestones.createTitle')}
                    </h4>
                    <p className="mt-1 max-w-[200px] text-sm text-ink-muted">
                      {t('goals.milestones.createHint')}
                    </p>
                  </button>
                </div>
              </section>

              <section className="grid grid-cols-1 gap-6 pb-8 lg:grid-cols-12">
                <div className="flex flex-col justify-between rounded-xl border border-line bg-surface p-6 shadow-sm lg:col-span-8">
                  <div>
                    <div className="flex flex-col justify-between gap-2 pb-4 sm:flex-row sm:items-center">
                      <div>
                        <h3 className="text-md font-semibold text-primary">
                          {t('goals.allocation.title')}
                        </h3>
                        <p className="text-sm text-ink-muted">
                          {t('goals.allocation.subtitle', {
                            amount: format.currency(surplusCents / 100),
                          })}
                        </p>
                      </div>
                      <span
                        className={`inline-flex items-center gap-1.5 self-start rounded-full px-3 py-1 text-2xs font-semibold ${
                          unallocatedCents > 0
                            ? 'bg-accent/10 text-accent-strong'
                            : 'bg-secondary/10 text-positive'
                        }`}
                      >
                        <span
                          className={`size-2 rounded-full ${
                            unallocatedCents > 0 ? 'bg-accent' : 'bg-secondary'
                          }`}
                        />
                        <span className="num">
                          {t('goals.allocation.cushion', {
                            amount: format.currency(unallocatedCents / 100),
                          })}
                        </span>
                      </span>
                    </div>

                    {loaded.goals.length === 0 ? (
                      <p className="empty-note">{t('goals.allocation.empty')}</p>
                    ) : (
                      <>
                        <div className="mt-4 flex h-3 w-full overflow-hidden rounded-full bg-surface-low">
                          {loaded.goals.map((goal, index) => {
                            const width =
                              surplusCents > 0
                                ? Math.min((allocCents(goal) / surplusCents) * 100, 100)
                                : 0;
                            return (
                              <span
                                key={goal.id}
                                className="h-full"
                                style={{
                                  width: `${width}%`,
                                  background: BAR_COLORS[index % BAR_COLORS.length],
                                }}
                              />
                            );
                          })}
                        </div>

                        <div className="mt-6 grid grid-cols-1 gap-x-8 gap-y-5 md:grid-cols-2">
                          {loaded.goals.map((goal, index) => (
                            <div key={goal.id}>
                              <div className="mb-1.5 flex items-center justify-between gap-2">
                                <div className="flex min-w-0 items-center gap-2">
                                  <span
                                    className="size-2.5 shrink-0 rounded-sm"
                                    style={{ background: BAR_COLORS[index % BAR_COLORS.length] }}
                                  />
                                  <span className="truncate text-sm font-medium text-primary">
                                    {goal.name}
                                  </span>
                                </div>
                                <span className="num shrink-0 text-sm font-semibold text-primary">
                                  {t('goals.perMonth', {
                                    amount: format.currency(allocCents(goal) / 100),
                                  })}
                                </span>
                              </div>
                              <input
                                type="range"
                                min={0}
                                max={sliderMax}
                                step={SLIDER_STEP_CENTS}
                                value={allocCents(goal)}
                                disabled={busy}
                                aria-label={t('goals.allocation.sliderAria', { name: goal.name })}
                                onChange={(event) =>
                                  setDraft((current) => ({
                                    ...current,
                                    [goal.id]: Number(event.target.value),
                                  }))
                                }
                                className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-line disabled:opacity-55"
                                style={{ accentColor: BAR_COLORS[index % BAR_COLORS.length] }}
                              />
                            </div>
                          ))}
                        </div>
                      </>
                    )}
                  </div>

                  <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-6">
                    <span className="num text-sm text-ink-muted">
                      {t('goals.allocation.allocated', {
                        allocated: format.currency(allocatedCents / 100),
                        surplus: format.currency(surplusCents / 100),
                      })}
                    </span>
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        className="btn h-9"
                        disabled={busy || loaded.goals.length === 0}
                        onClick={() => void runRebalance()}
                      >
                        {t('goals.allocation.rebalance')}
                      </button>
                      <button
                        type="button"
                        className="btn btn--primary h-9"
                        disabled={busy || loaded.goals.length === 0}
                        onClick={() => void saveAllocations()}
                      >
                        {t('goals.allocation.save')}
                      </button>
                    </div>
                  </div>
                  {message && (
                    <p
                      className={`mt-2 text-sm ${
                        message.tone === 'positive' ? 'text-positive' : 'text-negative'
                      }`}
                      role="status"
                    >
                      {message.text}
                    </p>
                  )}
                </div>

                <div className="flex flex-col justify-between rounded-xl border border-line bg-surface p-6 shadow-sm lg:col-span-4">
                  <div>
                    <div className="pb-4">
                      <h3 className="text-md font-semibold text-primary">
                        {t('goals.timeline.title')}
                      </h3>
                      <p className="text-sm text-ink-muted">{t('goals.timeline.subtitle')}</p>
                    </div>

                    {timeline.length === 0 ? (
                      <p className="empty-note">{t('goals.timeline.empty')}</p>
                    ) : (
                      <div className="relative mt-4 pl-6">
                        <span
                          className="absolute top-2 bottom-2 left-2 w-[2px] bg-line"
                          aria-hidden="true"
                        />
                        <ul className="flex flex-col gap-6">
                          {timeline.map((goal) => (
                            <li key={goal.id} className="relative">
                              <span
                                className={`absolute top-1.5 -left-[22px] size-3 rounded-full ring-4 ring-surface ${
                                  goal.on_track ? 'bg-secondary' : 'bg-error'
                                }`}
                              />
                              <span
                                className={`num text-2xs font-semibold uppercase ${
                                  goal.on_track ? 'text-positive' : 'text-negative'
                                }`}
                              >
                                {format.date(goal.projected_completion_date as string)}
                              </span>
                              <h4 className="text-md font-medium text-primary">{goal.name}</h4>
                              <p
                                className={`num mt-0.5 text-sm ${
                                  goal.on_track ? 'text-ink-muted' : 'text-negative'
                                }`}
                              >
                                {goal.on_track
                                  ? t('goals.timeline.target', {
                                      amount: format.currencyFit(goal.target, 12),
                                    })
                                  : t('goals.timeline.projected', {
                                      date: format.date(goal.projected_completion_date as string),
                                    })}
                              </p>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>

                  <div className="mt-6 flex items-start gap-3 rounded-lg border border-line bg-surface-low p-3.5">
                    <Icon
                      name={behindGoal ? 'error' : 'verified_user'}
                      size={20}
                      className={behindGoal ? 'text-negative' : 'text-positive'}
                    />
                    <div>
                      <span className="block text-sm font-semibold text-primary">
                        {t('goals.health.status', {
                          status: t(behindGoal ? 'goals.health.attention' : 'goals.health.strong'),
                        })}
                      </span>
                      <p className="text-sm text-ink-muted">
                        {behindGoal
                          ? t('goals.health.action', {
                              amount: format.currency(Math.abs(behindGoal.pacing_delta)),
                              name: behindGoal.name,
                            })
                          : t('goals.health.allOnTrack')}
                      </p>
                    </div>
                  </div>
                </div>
              </section>
            </div>
          );
        }}
      </Async>

      {creating && (
        <NewGoalModal
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            reload();
          }}
        />
      )}
      {depositGoal && (
        <DepositDrawer
          goal={depositGoal}
          onClose={() => setDepositGoal(null)}
          onSaved={() => {
            setDepositGoal(null);
            reload();
          }}
        />
      )}
      {historyGoal && <HistoryDrawer goal={historyGoal} onClose={() => setHistoryGoal(null)} />}
    </div>
  );
}
