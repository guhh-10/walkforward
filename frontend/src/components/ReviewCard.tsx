import { useState } from 'react';
import { updateTransaction } from '../api/transactions';
import type { TransactionOut } from '../api/types';
import { useReviewQueue } from '../hooks/useTransactions';
import { useI18n } from '../lib/i18n';
import { ConfidenceBadge } from './ConfidenceBadge';
import { Icon } from './Icon';
import { TransactionDrawer } from './TransactionDrawer';

/** Enough of the queue to chart the confidence split and bulk-approve in one pass. */
const PREVIEW_SIZE = 50;

type Tier = 'high' | 'medium' | 'low';

const TIERS: Tier[] = ['high', 'medium', 'low'];

/** §8.4 tiers — the same thresholds ConfidenceBadge uses. */
function tierOf(confidence: number): Tier {
  if (confidence >= 0.8) return 'high';
  if (confidence >= 0.5) return 'medium';
  return 'low';
}

/** Confirms the model's guess, leaving the final category untouched. */
function predictedCategoryId(txn: TransactionOut): number {
  return txn.classification?.predicted_category_id ?? txn.category_id;
}

/** Colour of each confidence segment in the split bar. */
const SEG_TONE: Record<Tier, string> = {
  high: 'bg-emerald-500',
  medium: 'bg-amber-400',
  low: 'bg-rose-400',
};

/** Details · predicted category · actions; shared by every queued row. */
const ROW_COLS = 'grid-cols-[minmax(0,1fr)_minmax(0,16rem)_minmax(0,10rem)]';

export function ReviewCard() {
  const { t, format } = useI18n();
  const [expanded, setExpanded] = useState(false);
  const [editing, setEditing] = useState<TransactionOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const queue = useReviewQueue(1, PREVIEW_SIZE);

  const data = queue.data;
  if (data === null || data.total === 0) return null;

  const items = data.items;
  const counts: Record<Tier, number> = { high: 0, medium: 0, low: 0 };
  for (const txn of items) {
    counts[tierOf(txn.classification?.confidence ?? 0)] += 1;
  }
  const confident = items.filter((txn) => tierOf(txn.classification?.confidence ?? 0) === 'high');
  const split = t('reviewCard.split', {
    high: counts.high,
    medium: counts.medium,
    low: counts.low,
  });
  const confidence = t('reviewCard.confidence', { split });

  async function confirm(candidates: TransactionOut[]) {
    setBusy(true);
    setError(null);
    try {
      await Promise.all(
        candidates.map((txn) =>
          updateTransaction(txn.id, {
            amount: txn.amount,
            type: txn.type,
            date: txn.date,
            description: txn.description,
            category_id: predictedCategoryId(txn),
          }),
        ),
      );
      setEditing(null);
      queue.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('reviewCard.error'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <section className="card" aria-label={t('reviewCard.aria')}>
        <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <span className="size-2 shrink-0 rounded-full bg-amber-500" />
              <h2 className="text-2xl font-semibold tracking-tight text-primary">
                {t('reviewCard.pending', { count: data.total })}
              </h2>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <span
                className="flex h-2 w-44 overflow-hidden rounded-full bg-surface-low"
                role="img"
                aria-label={confidence}
                title={confidence}
              >
                {TIERS.filter((tier) => counts[tier] > 0).map((tier) => (
                  <span
                    key={tier}
                    className={`h-full ${SEG_TONE[tier]}`}
                    style={{ flexGrow: counts[tier] }}
                    title={t('reviewCard.tierCount', {
                      count: counts[tier],
                      label: t(`reviewCard.tier.${tier}`),
                    })}
                  />
                ))}
              </span>
              <span className="text-sm text-ink-soft">{t('reviewCard.hint')}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="btn btn--primary h-9"
              disabled={busy || confident.length === 0}
              onClick={() => confirm(confident)}
            >
              <Icon name="done_all" size={16} />
              {t('reviewCard.approveHigh', { count: confident.length })}
            </button>
            <button
              type="button"
              className="btn h-9"
              aria-expanded={expanded}
              onClick={() => setExpanded((open) => !open)}
            >
              {t('reviewCard.reviewAll', { count: data.total })}
              <Icon name={expanded ? 'expand_less' : 'expand_more'} size={18} />
            </button>
          </div>
        </div>

        {expanded && (
          <ul className="flex flex-col">
            {items.map((txn) => (
              <li
                className={`txn-row ${ROW_COLS} border-t border-slate-100 px-1 first:border-t-0`}
                key={txn.id}
              >
                <div className="min-w-0">
                  <span className="block truncate text-md font-semibold text-primary">
                    {txn.description}
                  </span>
                  <span className="text-sm text-ink-soft">
                    {format.date(txn.date)} · {format.currency(txn.amount)}
                  </span>
                </div>

                <span className="flex min-w-0 flex-wrap items-center gap-2">
                  <span className="pill max-w-full truncate">
                    {txn.classification?.predicted_category}
                  </span>
                  {txn.classification && (
                    <ConfidenceBadge confidence={txn.classification.confidence} />
                  )}
                </span>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    className="btn btn--approve h-8"
                    disabled={busy}
                    onClick={() => confirm([txn])}
                  >
                    <Icon name="check" size={14} />
                    {t('reviewCard.confirm')}
                  </button>
                  <button
                    type="button"
                    className="icon-btn"
                    title={t('reviewCard.editCategory')}
                    aria-label={t('reviewCard.editAria', { description: txn.description })}
                    onClick={() => setEditing(txn)}
                  >
                    <Icon name="edit" size={16} />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}

        {error && (
          <p className="mt-2 text-sm text-negative" role="alert">
            {error}
          </p>
        )}
      </section>

      {editing && (
        <TransactionDrawer
          key={editing.id}
          txn={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            queue.reload();
          }}
        />
      )}
    </>
  );
}
