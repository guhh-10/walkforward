import { useHealth } from '../hooks/useHealth';
import { useT } from '../lib/i18n';

export function ApiStatus() {
  const t = useT();
  const health = useHealth();

  let tone = 'neutral';
  let label = t('api.checking');
  if (health.data) {
    tone = 'positive';
    label = t('api.connected');
  } else if (health.error) {
    tone = 'negative';
    label = t('api.offline');
  }

  return (
    <span className={`pill pill--${tone}`} role="status" title={health.error?.message}>
      <span className="inline-block size-2 shrink-0 rounded-full bg-current" />
      {label}
    </span>
  );
}
