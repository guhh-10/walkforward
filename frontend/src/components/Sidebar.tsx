import { APP_NAME, APP_VERSION } from '../config';
import type { PageId } from '../hooks/useHashPage';
import { useT } from '../lib/i18n';
import { useWorkspace } from '../lib/workspace';
import { Icon } from './Icon';

interface NavItem {
  labelKey: string;
  icon: string;
  page: PageId;
}

/** The five primary Workspace v2.0 destinations. */
const NAV_ITEMS: NavItem[] = [
  { labelKey: 'nav.dashboard', icon: 'dashboard', page: 'dashboard' },
  { labelKey: 'nav.transactions', icon: 'receipt_long', page: 'transactions' },
  { labelKey: 'nav.investments', icon: 'monitoring', page: 'investments' },
  { labelKey: 'nav.goals', icon: 'flag', page: 'goals' },
  { labelKey: 'nav.forecasting', icon: 'trending_up', page: 'forecasting' },
];

const NAV_BASE =
  'flex items-center gap-3 rounded-xl px-3.5 py-2.5 font-medium text-ink-muted no-underline transition-colors';

function NavLink({
  label,
  icon,
  page,
  active,
  onNavigate,
}: {
  label: string;
  icon: string;
  page: PageId;
  active: boolean;
  onNavigate: () => void;
}) {
  return (
    <a
      className={
        active
          ? `${NAV_BASE} bg-surface font-semibold text-ink shadow-sm`
          : `${NAV_BASE} hover:bg-surface/70 hover:text-ink`
      }
      href={`#${page}`}
      onClick={onNavigate}
      aria-current={active ? 'page' : undefined}
    >
      <Icon name={icon} className={active ? 'text-accent' : undefined} />
      <span>{label}</span>
    </a>
  );
}

/** First letters of a display name, e.g. "Jane Doe" -> "JD". */
function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

export function Sidebar({
  active,
  onAddTransaction,
  isOpen,
  isMobile,
  onClose,
}: {
  active: PageId;
  onAddTransaction: () => void;
  isOpen: boolean;
  isMobile: boolean;
  onClose: () => void;
}) {
  const t = useT();
  const { workspace } = useWorkspace();
  const name = workspace?.user_name ?? APP_NAME;

  return (
    <>
      {/* Dimmer behind the drawer; only exists below the 900px breakpoint. */}
      <div
        className={`fixed inset-0 z-30 bg-ink/40 backdrop-blur-sm transition-opacity min-[901px]:hidden ${
          isOpen ? 'opacity-100' : 'pointer-events-none opacity-0'
        }`}
        onClick={onClose}
        aria-hidden="true"
      />

      <aside
        id="app-sidebar"
        inert={isMobile && !isOpen}
        className={`frosted fixed inset-y-0 left-0 z-40 flex w-[256px] flex-col p-4 transition-transform duration-200 max-[900px]:-translate-x-full ${
          isOpen ? 'max-[900px]:translate-x-0' : ''
        }`}
      >
        <div className="mb-5 flex items-center gap-3 p-3">
          <div className="grid size-10 place-items-center rounded-xl bg-primary text-white shadow-sm">
            <Icon name="account_balance_wallet" size={22} />
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-2xl leading-none font-bold tracking-tight text-primary">
              {APP_NAME}
            </span>
            <span className="text-2xs leading-none font-semibold text-ink-muted">
              {APP_VERSION}
            </span>
          </div>
          <button
            type="button"
            className="icon-btn ml-auto size-8 min-[901px]:hidden"
            onClick={onClose}
            aria-label={t('nav.closeMenu')}
          >
            <Icon name="close" size={18} />
          </button>
        </div>

        <nav className="flex flex-col gap-1" aria-label={t('nav.ariaLabel')}>
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.labelKey}
              label={t(item.labelKey)}
              icon={item.icon}
              page={item.page}
              active={item.page === active}
              onNavigate={onClose}
            />
          ))}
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

        <div className="mt-auto flex items-center gap-3 rounded-xl border border-line bg-surface px-3 py-2.5 shadow-sm">
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-accent/15 text-xs font-semibold text-accent-strong">
            {initials(name)}
          </span>
          <div className="flex min-w-0 flex-1 flex-col">
            <span className="truncate text-sm font-semibold text-ink">{name}</span>
            {workspace?.user_email && (
              <span className="truncate text-2xs text-ink-soft">{workspace.user_email}</span>
            )}
          </div>
          <a
            className="icon-btn size-8 shrink-0 no-underline"
            href="#settings"
            title={t('nav.settings')}
            aria-label={t('nav.settings')}
            aria-current={active === 'settings' ? 'page' : undefined}
            onClick={onClose}
          >
            <Icon name="settings" size={18} />
          </a>
        </div>
      </aside>
    </>
  );
}
