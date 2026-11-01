import type { Reliability } from '../api/types';
import { useT } from '../lib/i18n';

const TONES: Record<Reliability, string> = {
  low: 'warning',
  medium: 'neutral',
  high: 'positive',
};

export function ReliabilityPill({ reliability }: { reliability: Reliability }) {
  const t = useT();
  return (
    <span className={`pill pill--${TONES[reliability]}`}>{t(`reliability.${reliability}`)}</span>
  );
}
