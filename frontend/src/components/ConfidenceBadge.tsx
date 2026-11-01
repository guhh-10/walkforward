import { useI18n } from '../lib/i18n';

/** §8.4 confidence tiers: presentation-only, no auto-rejection. */
function tierOf(confidence: number): { tone: string; labelKey: string } {
  if (confidence >= 0.8) return { tone: 'positive', labelKey: 'confidence.high' };
  if (confidence >= 0.5) return { tone: 'warning', labelKey: 'confidence.medium' };
  return { tone: 'negative', labelKey: 'confidence.low' };
}

export function ConfidenceBadge({ confidence }: { confidence: number }) {
  const { t, format } = useI18n();
  const { tone, labelKey } = tierOf(confidence);
  const label = t(labelKey);
  return (
    <span className={`pill pill--${tone}`} title={t('confidence.title', { label })}>
      {format.percent(confidence * 100, 0)} · {label}
    </span>
  );
}
