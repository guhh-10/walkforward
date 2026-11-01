import type { ReactNode } from 'react';
import type { PageId } from '../hooks/useHashPage';
import { ApiStatus } from './ApiStatus';
import { Sidebar } from './Sidebar';
import { TopbarActions } from './TopbarActions';

interface AppShellProps {
  page: PageId;
  /** Page-specific controls shown on the left of the top bar. */
  toolbar?: ReactNode;
  onAddTransaction: () => void;
  onSearch: (term: string) => void;
  onOpenFilters: () => void;
  children: ReactNode;
}

export function AppShell({
  page,
  toolbar,
  onAddTransaction,
  onSearch,
  onOpenFilters,
  children,
}: AppShellProps) {
  return (
    <div className="flex min-h-screen">
      <Sidebar active={page} onAddTransaction={onAddTransaction} />
      <div className="ml-[256px] flex min-w-0 flex-1 flex-col max-[900px]:ml-0">
        <header className="sticky top-0 z-20 border-b border-line-soft bg-bg/85 backdrop-blur">
          <div className="mx-auto flex w-full max-w-[1200px] items-center justify-between gap-4 px-8 py-3.5 max-[900px]:px-4 max-[900px]:py-3">
            <div className="flex min-w-0 items-center gap-3">{toolbar}</div>
            <div className="flex min-w-0 items-center gap-3">
              <TopbarActions onSearch={onSearch} onOpenFilters={onOpenFilters} />
              <ApiStatus />
            </div>
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1200px] px-8 pt-6 pb-12 max-[900px]:px-4 max-[900px]:pt-4 max-[900px]:pb-8">
          {children}
        </main>
      </div>
    </div>
  );
}
