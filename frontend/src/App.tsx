import { useState } from 'react';
import { AppShell } from './components/AppShell';
import { MonthPicker } from './components/MonthPicker';
import { TransactionDrawer } from './components/TransactionDrawer';
import { useHashRoute } from './hooks/useHashPage';
import { currentMonth } from './lib/format';
import Dashboard from './pages/Dashboard';
import Forecast from './pages/Forecast';
import Goals from './pages/Goals';
import Investments from './pages/Investments';
import ModelEval from './pages/ModelEval';
import Review from './pages/Review';
import Settings from './pages/Settings';
import Transactions from './pages/Transactions';

function App() {
  const { page, params } = useHashRoute();
  const search = params.get('q') ?? '';
  const focusFilters = params.get('focus') === 'filters';
  const [month, setMonth] = useState(() => currentMonth());
  const [adding, setAdding] = useState(false);
  // Bumped after a create so the ledger remounts and shows the new row.
  const [ledgerKey, setLedgerKey] = useState(0);

  return (
    <>
      <AppShell
        page={page}
        toolbar={page === 'dashboard' ? <MonthPicker month={month} onChange={setMonth} /> : null}
        onAddTransaction={() => setAdding(true)}
        onSearch={(term) => {
          window.location.hash = term
            ? `#transactions?q=${encodeURIComponent(term)}`
            : '#transactions';
        }}
        onOpenFilters={() => {
          window.location.hash = '#transactions?focus=filters';
        }}
      >
        {page === 'dashboard' && <Dashboard month={month} />}
        {page === 'transactions' && (
          <Transactions
            key={`${ledgerKey}:${search}:${focusFilters}`}
            initialSearch={search}
            autoFocusFilters={focusFilters}
            onAddTransaction={() => setAdding(true)}
          />
        )}
        {page === 'investments' && <Investments />}
        {page === 'goals' && <Goals />}
        {page === 'forecasting' && <Forecast />}
        {page === 'review' && <Review />}
        {page === 'model' && <ModelEval />}
        {page === 'settings' && <Settings />}
      </AppShell>

      {adding && (
        <TransactionDrawer
          txn={null}
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            setLedgerKey((key) => key + 1);
          }}
        />
      )}
    </>
  );
}

export default App;
