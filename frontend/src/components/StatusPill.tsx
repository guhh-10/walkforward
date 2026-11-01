import type { ClassificationStatus } from '../api/types';
import { useT } from '../lib/i18n';

const TONES: Record<ClassificationStatus, 'positive' | 'warning' | null> = {
  PREDICTED: 'warning',
  CONFIRMED: 'positive',
  MANUALLY_CORRECTED: null,
};

/** Where a transaction sits in the classification workflow (§3.3). */
export function StatusPill({ status }: { status: ClassificationStatus }) {
  const t = useT();
  const tone = TONES[status];
  return (
    <span className={tone ? `pill pill--${tone}` : 'pill'}>
      <span className="inline-block size-2 shrink-0 rounded-full bg-current" />
      {t(`status.${status}`)}
    </span>
  );
}
