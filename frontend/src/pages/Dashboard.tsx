import { Fragment, useState, type ReactNode } from 'react';
import type { DashboardRange } from '../api/types';
import { ActivityHeatmap } from '../components/ActivityHeatmap';
import { Async } from '../components/Async';
import { CustomizeDrawer } from '../components/CustomizeDrawer';
import { DashboardTransactions } from '../components/DashboardTransactions';
import { GoalPreviewCards } from '../components/GoalPreviewCards';
import { Icon } from '../components/Icon';
import { InvestmentsMiniCard } from '../components/InvestmentsMiniCard';
import { MoneyFlowChart, type MoneyFlowMode } from '../components/MoneyFlowChart';
import { PeriodDonut } from '../components/PeriodDonut';
import { PeriodKpis } from '../components/PeriodKpis';
import { useCashflow } from '../hooks/useCashflow';
import { useGoalsPreview } from '../hooks/useGoals';
import { useInvestmentsPreview } from '../hooks/useInvestments';
import { useActivityHeatmap, usePeriodSummary } from '../hooks/useSummary';
import { resolveLayout, toStoredLayout, type DashboardSection } from '../lib/dashboardLayout';
import { useI18n } from '../lib/i18n';
import { useWorkspace } from '../lib/workspace';

/** Picks the `dashboard.greeting` key for the current time of day. */
function dayPart(): 'morning' | 'afternoon' | 'evening' {
  const hour = new Date().getHours();
  if (hour < 12) return 'morning';
  if (hour < 18) return 'afternoon';
  return 'evening';
}

/** Short windows read best daily; a year or more reads best weekly. */
function bucketFor(range: DashboardRange): 'day' | 'week' {
  return range === 'YTD' || range === '1Y' ? 'week' : 'day';
}

/** A fixed 30-day window ending today for the activity heatmap. */
function heatmapWindow(): { from: string; to: string } {
  const to = new Date();
  const from = new Date(to);
  from.setDate(to.getDate() - 29);
  const iso = (date: Date) => {
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${date.getFullYear()}-${month}-${day}`;
  };
  return { from: iso(from), to: iso(to) };
}

export default function Dashboard() {
  const { t } = useI18n();
  const { workspace, save } = useWorkspace();
  const [range, setRange] = useState<DashboardRange>('30D');
  const [mode, setMode] = useState<MoneyFlowMode>('leftover');
  const [customizing, setCustomizing] = useState(false);

  const layout = resolveLayout(workspace?.dashboard_layout ?? null);

  const heatmapRange = heatmapWindow();
  const summary = usePeriodSummary(range);
  const flow = useCashflow(range, bucketFor(range));
  const heatmap = useActivityHeatmap(heatmapRange.from, heatmapRange.to);
  const goals = useGoalsPreview();
  const investments = useInvestmentsPreview();

  // One renderer per customizable section; the saved layout decides order and
  // visibility (§5.5.2).
  const sections: Record<DashboardSection, ReactNode> = {
    kpis: (
      <Async query={summary} minHeight={132}>
        {(data) => <PeriodKpis summary={data} />}
      </Async>
    ),
    flow: (
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Async query={flow} minHeight={300}>
          {(series) => (
            <MoneyFlowChart
              series={series}
              range={range}
              onRangeChange={setRange}
              mode={mode}
              onModeChange={setMode}
            />
          )}
        </Async>
        <Async query={summary} minHeight={300}>
          {(data) => <PeriodDonut summary={data} />}
        </Async>
      </div>
    ),
    goals: (
      <Async query={goals} minHeight={200}>
        {(data) => <GoalPreviewCards preview={data} />}
      </Async>
    ),
    activity: (
      <Async query={heatmap} minHeight={280}>
        {(data) => <ActivityHeatmap heatmap={data} />}
      </Async>
    ),
    investments: (
      <Async query={investments} minHeight={280}>
        {(data) => <InvestmentsMiniCard preview={data} />}
      </Async>
    ),
    transactions: <DashboardTransactions />,
  };

  const visible = layout.order.filter((id) => !layout.hidden.includes(id));
  // The heatmap and the investments card share a row when both are visible.
  const paired = visible.includes('activity') && visible.includes('investments');
  const placed = new Set<DashboardSection>();
  const rows: ReactNode[] = [];
  for (const id of visible) {
    if (placed.has(id)) continue;
    if (paired && (id === 'activity' || id === 'investments')) {
      placed.add('activity');
      placed.add('investments');
      rows.push(
        <div key="activity-row" className="grid gap-4 lg:grid-cols-[2fr_1fr]">
          {sections.activity}
          {sections.investments}
        </div>,
      );
    } else {
      placed.add(id);
      rows.push(<Fragment key={id}>{sections[id]}</Fragment>);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <section className="hero-banner flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t(`dashboard.greeting.${dayPart()}`)}
          </h1>
          <p className="text-ink-muted">
            {t('dashboard.subtitle', { range: t(`dashboard.range.${range}`) })}
          </p>
        </div>
        <button type="button" className="btn h-9" onClick={() => setCustomizing(true)}>
          <Icon name="tune" size={18} />
          {t('dashboard.customize.open')}
        </button>
      </section>

      {rows}

      {customizing && (
        <CustomizeDrawer
          layout={layout}
          onSave={(next) => save({ dashboard_layout: toStoredLayout(next) })}
          onClose={() => setCustomizing(false)}
        />
      )}
    </div>
  );
}
