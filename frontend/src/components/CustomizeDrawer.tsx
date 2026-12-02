import { useEffect, useState } from 'react';
import { useI18n } from '../lib/i18n';
import type { DashboardLayout, DashboardSection } from '../lib/dashboardLayout';
import { Icon } from './Icon';

interface CustomizeDrawerProps {
  layout: DashboardLayout;
  /** Persists the draft through `PATCH /api/workspace`. */
  onSave: (layout: DashboardLayout) => Promise<void>;
  onClose: () => void;
}

/** Reorders toggles visibility of the Dashboard sections (§5.5.2). */
export function CustomizeDrawer({ layout, onSave, onClose }: CustomizeDrawerProps) {
  const { t } = useI18n();
  const [draft, setDraft] = useState<DashboardLayout>(layout);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  function move(index: number, delta: number) {
    const next = [...draft.order];
    const target = index + delta;
    if (target < 0 || target >= next.length) return;
    [next[index], next[target]] = [next[target], next[index]];
    setDraft({ ...draft, order: next });
  }

  function toggle(id: DashboardSection) {
    setDraft({
      ...draft,
      hidden: draft.hidden.includes(id)
        ? draft.hidden.filter((value) => value !== id)
        : [...draft.hidden, id],
    });
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await onSave(draft);
      onClose();
    } catch {
      setError(t('dashboard.customize.error'));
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
        aria-labelledby="customize-drawer-title"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line-soft px-5 py-4">
          <div>
            <h2
              id="customize-drawer-title"
              className="text-2xl font-semibold tracking-tight text-primary"
            >
              {t('dashboard.customize.title')}
            </h2>
            <p className="card__sub mt-0.5">{t('dashboard.customize.subtitle')}</p>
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

        <div className="flex flex-1 flex-col gap-2 overflow-y-auto px-5 py-4">
          {draft.order.map((id, index) => {
            const hidden = draft.hidden.includes(id);
            const name = t(`dashboard.customize.sections.${id}`);
            return (
              <div
                key={id}
                className={`flex items-center gap-2 rounded-xl border border-line bg-surface px-3 py-2 ${
                  hidden ? 'opacity-55' : ''
                }`}
              >
                <Icon name="drag_indicator" size={18} className="text-ink-soft" />
                <span className="min-w-0 flex-1 truncate text-md font-semibold text-primary">
                  {name}
                </span>
                <button
                  type="button"
                  className="icon-btn size-8"
                  aria-label={t('dashboard.customize.moveUp', { name })}
                  disabled={index === 0}
                  onClick={() => move(index, -1)}
                >
                  <Icon name="arrow_upward" size={16} />
                </button>
                <button
                  type="button"
                  className="icon-btn size-8"
                  aria-label={t('dashboard.customize.moveDown', { name })}
                  disabled={index === draft.order.length - 1}
                  onClick={() => move(index, 1)}
                >
                  <Icon name="arrow_downward" size={16} />
                </button>
                <button
                  type="button"
                  className="icon-btn size-8"
                  aria-pressed={!hidden}
                  aria-label={
                    hidden
                      ? t('dashboard.customize.show', { name })
                      : t('dashboard.customize.hide', { name })
                  }
                  onClick={() => toggle(id)}
                >
                  <Icon name={hidden ? 'visibility_off' : 'visibility'} size={16} />
                </button>
              </div>
            );
          })}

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
          <button
            type="button"
            className="btn btn--primary h-9"
            disabled={busy}
            onClick={() => void save()}
          >
            <Icon name="check" size={18} />
            {t('dashboard.customize.save')}
          </button>
        </footer>
      </aside>
    </div>
  );
}
