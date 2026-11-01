import { useEffect, useState } from 'react';
import { createTransaction, updateTransaction } from '../api/transactions';
import type { Category, TransactionOut, TransactionType } from '../api/types';
import { useCategories } from '../hooks/useCategories';
import { useI18n } from '../lib/i18n';
import { Icon } from './Icon';
import { Select } from './Select';

const TYPE_TOGGLES: { value: TransactionType; labelKey: string }[] = [
  { value: 'expense', labelKey: 'drawer.expense' },
  { value: 'income', labelKey: 'drawer.income' },
];

interface TransactionDrawerProps {
  /** The transaction to edit, or null to add a new one. */
  txn: TransactionOut | null;
  onClose: () => void;
  /** Called after a successful save so the caller can refresh its lists. */
  onSaved: () => void;
}

function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

/**
 * Add or edit a transaction in a slide-over. Confirming the classifier's guess
 * is an ordinary save: the backend derives CONFIRMED vs MANUALLY_CORRECTED (§3.3).
 */
export function TransactionDrawer({ txn, onClose, onSaved }: TransactionDrawerProps) {
  const { t, format } = useI18n();
  const isEdit = txn !== null;
  const predictedId = txn?.classification?.predicted_category_id ?? null;
  const [type, setType] = useState<TransactionType>(txn?.type ?? 'expense');
  const [amount, setAmount] = useState(txn ? String(txn.amount) : '');
  const [description, setDescription] = useState(txn?.description ?? '');
  const [picked, setPicked] = useState<number | null>(
    txn ? (predictedId ?? txn.category_id) : null,
  );
  const [date, setDate] = useState(txn?.date ?? todayIso());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const categories = useCategories();

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  const options = (categories.data ?? []).filter((category: Category) => category.type === type);
  // Adding starts without a pick: fall back to the first category of the type.
  const categoryId = picked ?? options[0]?.id ?? null;
  const isCorrection = predictedId !== null && categoryId !== predictedId;

  function changeType(next: TransactionType) {
    setType(next);
    if (!(categories.data ?? []).some((c) => c.id === categoryId && c.type === next)) {
      setPicked(null);
    }
  }

  async function submit(nextCategoryId: number) {
    const value = Number(amount);
    if (!Number.isFinite(value) || value <= 0) {
      setError(t('drawer.error.amount'));
      return;
    }
    if (description.trim() === '') {
      setError(t('drawer.error.description'));
      return;
    }
    setBusy(true);
    setError(null);
    const body = {
      amount: value,
      type,
      date,
      description: description.trim(),
      category_id: nextCategoryId,
    };
    try {
      if (txn) await updateTransaction(txn.id, body);
      else await createTransaction(body);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('drawer.error.save'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40"
        aria-label={t('drawer.closeEditor')}
        onClick={onClose}
      />
      <aside
        className="animate-drawer absolute inset-y-0 right-0 flex w-full max-w-md flex-col border-l border-line-soft bg-bg shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="txn-drawer-title"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line-soft px-5 py-4">
          <div>
            <div className="flex items-center gap-2">
              <h2
                id="txn-drawer-title"
                className="text-2xl font-semibold tracking-tight text-primary"
              >
                {isEdit ? t('drawer.titleEdit') : t('drawer.titleAdd')}
              </h2>
              {txn?.classification?.status === 'PREDICTED' && (
                <span className="pill pill--warning">{t('drawer.needsConfirmation')}</span>
              )}
            </div>
            <p className="card__sub mt-0.5">
              {txn
                ? `${format.date(txn.date)} · ${format.currency(txn.amount)}`
                : t('drawer.subtitleAdd')}
            </p>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={onClose}
            aria-label={t('common.close')}
          >
            <Icon name="close" size={20} />
          </button>
        </header>

        <div className="flex flex-1 flex-col gap-4 overflow-y-auto px-5 py-4">
          {txn?.classification && (
            <div className="flex items-start gap-3 rounded-2xl border border-blue-200 bg-blue-50/70 p-3.5">
              <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-blue-100 text-blue-600">
                <Icon name="auto_awesome" size={18} />
              </span>
              <div>
                <span className="text-2xs font-semibold tracking-wide text-blue-700 uppercase">
                  {t('drawer.smartSuggestion')}
                </span>
                <p className="text-sm text-ink-muted">
                  {txn.classification.status === 'PREDICTED'
                    ? t('drawer.predictedAs', {
                        category: txn.classification.predicted_category,
                        pct: format.percent(txn.classification.confidence * 100, 0),
                      })
                    : t('drawer.alreadyCategorized', { category: txn.category_name })}
                </p>
              </div>
            </div>
          )}

          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between gap-3">
              <span className="metric__label">{t('drawer.amountAndType')}</span>
              <div
                className="flex gap-1 rounded-xl bg-surface-low p-0.5"
                role="group"
                aria-label={t('drawer.typeGroup')}
              >
                {TYPE_TOGGLES.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    className={`cursor-pointer rounded-lg px-3 py-1 text-sm font-semibold transition-colors ${
                      type === option.value
                        ? 'bg-surface text-primary shadow-sm'
                        : 'text-ink-soft hover:text-ink'
                    }`}
                    aria-pressed={type === option.value}
                    disabled={busy}
                    onClick={() => changeType(option.value)}
                  >
                    {t(option.labelKey)}
                  </button>
                ))}
              </div>
            </div>
            <input
              className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-2xl font-semibold tabular-nums text-primary transition-colors outline-none focus:border-accent"
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={amount}
              disabled={busy}
              aria-label={t('drawer.amount')}
              onChange={(event) => setAmount(event.target.value)}
            />
          </div>

          <div className="flex flex-col gap-2">
            <label className="metric__label" htmlFor="txn-description">
              {t('drawer.description')}
            </label>
            <input
              id="txn-description"
              className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-base text-ink transition-colors outline-none focus:border-accent disabled:opacity-55"
              type="text"
              value={description}
              disabled={busy}
              onChange={(event) => setDescription(event.target.value)}
            />
          </div>

          <div className="flex flex-col gap-2">
            <Select
              label={t('drawer.category')}
              value={categoryId}
              options={options.map((c) => ({
                value: c.id,
                label: c.name,
              }))}
              disabled={busy}
              onChange={(val) => setPicked(val)}
            />
          </div>

          <div className="flex flex-col gap-2">
            <label className="metric__label" htmlFor="txn-date">
              {t('drawer.date')}
            </label>
            <input
              id="txn-date"
              className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-base text-ink transition-colors outline-none focus:border-accent disabled:opacity-55"
              type="date"
              value={date}
              disabled={busy}
              onChange={(event) => setDate(event.target.value)}
            />
          </div>

          {error && (
            <p className="text-sm text-negative" role="alert">
              {error}
            </p>
          )}
        </div>

        <footer className="flex items-center justify-between gap-3 border-t border-line-soft px-5 py-4">
          <button type="button" className="btn btn--ghost" onClick={onClose} disabled={busy}>
            {t('common.cancel')}
          </button>
          <div className="flex items-center gap-2">
            {isEdit ? (
              <>
                <button
                  type="button"
                  className="btn h-9"
                  disabled={busy || categoryId === null}
                  onClick={() => categoryId !== null && void submit(categoryId)}
                >
                  {isCorrection ? t('drawer.saveCorrection') : t('drawer.saveChanges')}
                </button>
                {predictedId !== null && (
                  <button
                    type="button"
                    className="btn btn--primary h-9"
                    disabled={busy}
                    onClick={() => void submit(predictedId)}
                  >
                    <Icon name="auto_awesome" size={18} />
                    {t('drawer.confirmAndLearn')}
                  </button>
                )}
              </>
            ) : (
              <button
                type="button"
                className="btn btn--primary h-9"
                disabled={busy || categoryId === null}
                onClick={() => categoryId !== null && void submit(categoryId)}
              >
                <Icon name="add" size={18} />
                {t('nav.addTransaction')}
              </button>
            )}
          </div>
        </footer>
      </aside>
    </div>
  );
}
