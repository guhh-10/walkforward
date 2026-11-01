import { useState } from 'react';
import { updateTransaction } from '../api/transactions';
import type { Category, TransactionOut } from '../api/types';
import { Async } from '../components/Async';
import { ConfidenceBadge } from '../components/ConfidenceBadge';
import { Icon } from '../components/Icon';
import { Select } from '../components/Select';
import { useCategories } from '../hooks/useCategories';
import { useReviewQueue } from '../hooks/useTransactions';
import { useI18n, useT } from '../lib/i18n';

const PAGE_SIZE = 10;

/**
 * Shared row template: details · predicted category · category picker · action.
 * Merchant (1fr) is flexible, others sized for labels and controls.
 */
const ROW_COLS = 'grid-cols-[minmax(0,1fr)_12rem_12rem_9rem]';

function ReviewRow({
  txn,
  categories,
  onReviewed,
}: {
  txn: TransactionOut;
  categories: Category[];
  onReviewed: () => void;
}) {
  const { t, format } = useI18n();
  const predictedId = txn.classification?.predicted_category_id ?? txn.category_id;
  const [selected, setSelected] = useState(predictedId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isCorrection = selected !== predictedId;
  const options = categories.filter((c) => c.type === txn.type);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await updateTransaction(txn.id, {
        amount: txn.amount,
        type: txn.type,
        date: txn.date,
        description: txn.description,
        category_id: selected,
      });
      onReviewed();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('review.saveError'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className={`txn-row ${ROW_COLS} border-t border-slate-100 px-1 first:border-t-0`}>
      <div className="min-w-0">
        <div className="truncate text-md font-semibold text-primary">{txn.description}</div>
        <div className="text-sm text-ink-soft">
          {format.date(txn.date)} · {format.currency(txn.amount)}
        </div>
      </div>

      <div className="flex min-w-0 flex-col items-start gap-0.5">
        <span className="text-2xs font-semibold tracking-wide text-ink-soft uppercase">
          {t('review.prediction')}
        </span>
        <span className="w-full truncate text-md font-semibold text-primary">
          {txn.classification?.predicted_category}
        </span>
        {txn.classification && <ConfidenceBadge confidence={txn.classification.confidence} />}
      </div>

      <Select
        value={selected}
        options={options.map((c) => ({ value: c.id, label: c.name }))}
        disabled={busy}
        searchable={false}
        placeholder={t('review.pickCategory')}
        onChange={(val) => setSelected(val)}
      />

      <button
        type="button"
        className="btn btn--primary h-9 w-full"
        onClick={save}
        disabled={busy || !txn.classification}
      >
        {isCorrection ? t('review.saveCorrection') : t('review.confirm')}
      </button>

      {error && (
        <p className="col-span-full text-sm text-negative" role="alert">
          {error}
        </p>
      )}
    </li>
  );
}

function EmptyQueue() {
  const t = useT();
  return (
    <section className="card flex flex-col items-start gap-2">
      <Icon name="task_alt" size={32} className="text-emerald-600" />
      <h2 className="card__title">{t('review.empty.title')}</h2>
      <p className="text-ink-muted">{t('review.empty.body')}</p>
    </section>
  );
}

export default function Review() {
  const t = useT();
  const [page, setPage] = useState(1);
  const queue = useReviewQueue(page, PAGE_SIZE);
  const categories = useCategories();

  const total = queue.data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // Reviewing the last item of a later page would leave that page empty; step back.
  function reviewedLastOfPage(remaining: number) {
    if (remaining === 0 && page > 1) setPage((current) => current - 1);
    else queue.reload();
  }

  return (
    <div className="flex flex-col gap-4">
      <section>
        <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
          {t('review.title')}
        </h1>
        <p className="text-ink-muted">{t('review.subtitle')}</p>
      </section>

      <Async query={queue} minHeight={240}>
        {(data) =>
          data.items.length === 0 ? (
            <EmptyQueue />
          ) : (
            <Async query={categories} minHeight={240}>
              {(cats) => (
                <section className="card">
                  <div className="card__head">
                    <div>
                      <h2 className="card__title">{t('review.pendingTitle')}</h2>
                      <p className="card__sub">{t('review.count', { count: total })}</p>
                    </div>
                  </div>

                  <ul className="flex flex-col">
                    {data.items.map((txn) => (
                      <ReviewRow
                        key={txn.id}
                        txn={txn}
                        categories={cats}
                        onReviewed={() => reviewedLastOfPage(data.items.length - 1)}
                      />
                    ))}
                  </ul>

                  {total > PAGE_SIZE && (
                    <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-3">
                      <button
                        type="button"
                        className="btn h-9"
                        disabled={page <= 1}
                        onClick={() => setPage((current) => current - 1)}
                      >
                        {t('common.previous')}
                      </button>
                      <span className="card__sub">{t('review.page', { page, pageCount })}</span>
                      <button
                        type="button"
                        className="btn h-9"
                        disabled={page >= pageCount}
                        onClick={() => setPage((current) => current + 1)}
                      >
                        {t('common.next')}
                      </button>
                    </div>
                  )}
                </section>
              )}
            </Async>
          )
        }
      </Async>
    </div>
  );
}
