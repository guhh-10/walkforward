import { useEffect, useState } from 'react';
import { createAccount, deleteAccount } from '../api/accounts';
import type { AccountType, Currency } from '../api/types';
import { Async } from '../components/Async';
import { Icon } from '../components/Icon';
import { Select } from '../components/Select';
import { useAccounts } from '../hooks/useAccounts';
import { LANGUAGES, useI18n, type Language } from '../lib/i18n';
import { useWorkspace } from '../lib/workspace';

const CURRENCIES: { value: Currency; labelKey: string }[] = [
  { value: 'USD', labelKey: 'settings.currency.options.usd' },
  { value: 'IDR', labelKey: 'settings.currency.options.idr' },
];

const ACCOUNT_TYPES: { value: AccountType; labelKey: string }[] = [
  { value: 'checking', labelKey: 'settings.accounts.types.checking' },
  { value: 'credit', labelKey: 'settings.accounts.types.credit' },
  { value: 'savings', labelKey: 'settings.accounts.types.savings' },
  { value: 'brokerage', labelKey: 'settings.accounts.types.brokerage' },
];

function AccountManager() {
  const { t, format } = useI18n();
  const accounts = useAccounts();
  const [name, setName] = useState('');
  const [institution, setInstitution] = useState('');
  const [mask, setMask] = useState('');
  const [type, setType] = useState<AccountType>('checking');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function add() {
    if (name.trim() === '') {
      setError(t('settings.accounts.error.name'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await createAccount({
        name: name.trim(),
        account_type: type,
        institution: institution.trim() || null,
        mask_last4: mask.trim() || null,
      });
      setName('');
      setInstitution('');
      setMask('');
      accounts.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('settings.accounts.error.save'));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    setBusy(true);
    setError(null);
    try {
      await deleteAccount(id);
      accounts.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('settings.accounts.error.remove'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <div className="card__head">
        <div>
          <h2 className="card__title">{t('settings.accounts.section')}</h2>
          <p className="card__sub">{t('settings.accounts.description')}</p>
        </div>
      </div>

      <Async query={accounts} minHeight={80}>
        {(data) =>
          data.length === 0 ? (
            <p className="empty-note">{t('settings.accounts.empty')}</p>
          ) : (
            <ul className="flex flex-col divide-y divide-line-soft">
              {data.map((account) => (
                <li key={account.id} className="flex items-center gap-3 py-2.5">
                  <span className="grid size-9 shrink-0 place-items-center rounded-xl border border-line bg-surface-low text-ink-muted">
                    <Icon name="account_balance" size={18} />
                  </span>
                  <div className="flex min-w-0 flex-1 flex-col">
                    <span className="truncate text-sm font-semibold text-ink">
                      {account.name}
                      {account.mask_last4 && (
                        <span className="ml-1.5 text-ink-soft">{`••${account.mask_last4}`}</span>
                      )}
                    </span>
                    <span className="text-2xs text-ink-soft">
                      {t(`settings.accounts.types.${account.account_type}`)}
                    </span>
                  </div>
                  <span className="num text-sm font-semibold text-ink">
                    {format.currency(account.balance)}
                  </span>
                  <button
                    type="button"
                    className="icon-btn size-8"
                    disabled={busy}
                    title={t('settings.accounts.remove')}
                    aria-label={t('settings.accounts.remove')}
                    onClick={() => void remove(account.id)}
                  >
                    <Icon name="delete" size={18} />
                  </button>
                </li>
              ))}
            </ul>
          )
        }
      </Async>

      <div className="mt-3 flex flex-wrap items-end gap-3 border-t border-line-soft pt-3">
        <label className="flex min-w-40 flex-1 flex-col gap-1">
          <span className="metric__label">{t('settings.accounts.name')}</span>
          <input
            className="rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-accent disabled:opacity-55"
            value={name}
            disabled={busy}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <label className="flex w-36 flex-col gap-1">
          <span className="metric__label">{t('settings.accounts.institution')}</span>
          <input
            className="rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-accent disabled:opacity-55"
            value={institution}
            disabled={busy}
            onChange={(event) => setInstitution(event.target.value)}
          />
        </label>
        <label className="flex w-24 flex-col gap-1">
          <span className="metric__label">{t('settings.accounts.mask')}</span>
          <input
            className="rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-accent disabled:opacity-55"
            value={mask}
            maxLength={4}
            disabled={busy}
            onChange={(event) => setMask(event.target.value)}
          />
        </label>
        <div className="w-40">
          <Select
            label={t('settings.accounts.type')}
            value={type}
            searchable={false}
            options={ACCOUNT_TYPES.map((option) => ({
              value: option.value,
              label: t(option.labelKey),
            }))}
            onChange={(value) => setType(value as AccountType)}
          />
        </div>
        <button
          type="button"
          className="btn btn--primary h-9"
          disabled={busy}
          onClick={() => void add()}
        >
          <Icon name="add" size={18} />
          {t('settings.accounts.add')}
        </button>
      </div>

      {error && (
        <p className="mt-2 text-sm text-negative" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

export default function Settings() {
  const { t, language, setLanguage } = useI18n();
  const { workspace, currency, setCurrency, error } = useWorkspace();

  // Surface a failed currency save without blocking the toggle itself.
  const [saveError, setSaveError] = useState<string | null>(null);
  useEffect(() => {
    if (error) setSaveError(error.message);
  }, [error]);

  return (
    <div className="flex flex-col gap-4">
      <section className="flex flex-col gap-1.5">
        <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
          {t('settings.title')}
        </h1>
        <p className="text-ink-muted">{t('settings.subtitle')}</p>
      </section>

      <section className="card">
        <div className="card__head">
          <div>
            <h2 className="card__title">{t('settings.currency.section')}</h2>
            <p className="card__sub">{t('settings.currency.description')}</p>
          </div>
        </div>
        <div className="segmented" role="group" aria-label={t('settings.currency.label')}>
          {CURRENCIES.map((option) => (
            <button
              key={option.value}
              type="button"
              className={`segmented__item ${currency === option.value ? 'segmented__item--active' : ''}`}
              aria-pressed={currency === option.value}
              onClick={() => {
                setSaveError(null);
                void setCurrency(option.value).catch((err: unknown) => {
                  setSaveError(err instanceof Error ? err.message : String(err));
                });
              }}
            >
              {t(option.labelKey)}
            </button>
          ))}
        </div>
        {saveError && (
          <p className="mt-2 text-sm text-negative" role="alert">
            {saveError}
          </p>
        )}
      </section>

      <section className="card">
        <div className="card__head">
          <div>
            <h2 className="card__title">{t('settings.language.section')}</h2>
            <p className="card__sub">{t('settings.language.description')}</p>
          </div>
        </div>
        <div className="max-w-xs">
          <Select
            label={t('settings.language.label')}
            value={language}
            options={LANGUAGES.map((option) => ({
              value: option.value,
              label: t(option.labelKey),
            }))}
            searchable={false}
            onChange={(value) => setLanguage(value as Language)}
          />
        </div>
      </section>

      <section className="card">
        <div className="card__head">
          <div>
            <h2 className="card__title">{t('settings.profile.section')}</h2>
            <p className="card__sub">{t('settings.profile.description')}</p>
          </div>
        </div>
        <p className="text-lg font-semibold text-ink">{workspace?.user_name}</p>
        {workspace?.user_email && <p className="text-sm text-ink-soft">{workspace.user_email}</p>}
      </section>

      <AccountManager />
    </div>
  );
}
