import { APP_NAME } from '../config';
import type { PageId } from '../hooks/useHashPage';
import { useT } from '../lib/i18n';
import { Icon } from './Icon';

interface NavItem {
  labelKey: string;
  icon: string;
  /** Items without a page are not built yet (see the roadmap). */
  page?: PageId;
}

const NAV_ITEMS: NavItem[] = [
  { labelKey: 'nav.overview', icon: 'dashboard', page: 'overview' },
  { labelKey: 'nav.transactions', icon: 'receipt_long', page: 'transactions' },
  { labelKey: 'nav.review', icon: 'fact_check', page: 'review' },
  { labelKey: 'nav.forecast', icon: 'trending_up', page: 'forecast' },
  { labelKey: 'nav.categories', icon: 'category' },
  { labelKey: 'nav.model', icon: 'model_training', page: 'model' },
];

const NAV_BASE =
  'flex items-center gap-3 rounded-xl px-3.5 py-2.5 font-medium text-ink-muted no-underline transition-colors';

function NavLink({
  label,
  icon,
  page,
  active,
}: {
  label: string;
  icon: string;
  page: PageId;
  active: boolean;
}) {
  return (
    <a
      className={
        active
          ? `${NAV_BASE} bg-surface font-semibold text-ink shadow-sm`
          : `${NAV_BASE} hover:bg-surface/70 hover:text-ink`
      }
      href={`#${page}`}
      aria-current={active ? 'page' : undefined}
    >
      <Icon name={icon} className={active ? 'text-primary' : undefined} />
      <span>{label}</span>
    </a>
  );
}

export function Sidebar({
  active,
  onAddTransaction,
}: {
  active: PageId;
  onAddTransaction: () => void;
}) {
  const t = useT();

  return (
    <aside className="fixed inset-y-0 left-0 z-30 flex w-[256px] flex-col border-r border-line-soft bg-bg p-4 max-[900px]:hidden">
      <div className="mb-5 flex items-center gap-3 p-3">
        <div className="grid size-10 place-items-center rounded-xl bg-primary text-white shadow-sm">
          <Icon name="account_balance_wallet" size={22} />
        </div>
        <div className="flex flex-col gap-1">
          <span className="text-2xl leading-none font-bold tracking-tight text-primary">
            {APP_NAME}
          </span>
          <span className="text-2xs leading-none font-semibold text-ink-muted">
            {t('app.tagline')}
          </span>
        </div>
      </div>

      <nav className="flex flex-col gap-1" aria-label={t('nav.ariaLabel')}>
        {NAV_ITEMS.map((item) =>
          item.page ? (
            <NavLink
              key={item.labelKey}
              label={t(item.labelKey)}
              icon={item.icon}
              page={item.page}
              active={item.page === active}
            />
          ) : (
            <span
              key={item.labelKey}
              className={`${NAV_BASE} cursor-not-allowed opacity-55`}
              aria-disabled="true"
            >
              <Icon name={item.icon} />
              <span>{t(item.labelKey)}</span>
              <span className="ml-auto rounded-full bg-neutral-bg px-2 text-2xs font-semibold text-ink-soft">
                {t('nav.soon')}
              </span>
            </span>
          ),
        )}
      </nav>

      <div className="mt-5 border-t border-line-soft pt-5">
        <button
          type="button"
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-primary-hover"
          onClick={onAddTransaction}
        >
          <Icon name="add" size={18} />
          {t('nav.addTransaction')}
        </button>
      </div>

      <div className="mt-auto border-t border-line-soft pt-4">
        <NavLink
          label={t('nav.settings')}
          icon="settings"
          page="settings"
          active={active === 'settings'}
        />
      </div>
    </aside>
  );
}
