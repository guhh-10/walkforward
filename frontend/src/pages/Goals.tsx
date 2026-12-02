import { Icon } from '../components/Icon';
import { useT } from '../lib/i18n';

/** Phase 4 placeholder: the Goals & surplus rebalancer domain is not built yet. */
export default function Goals() {
  const t = useT();

  return (
    <div className="flex flex-col gap-4">
      <section className="hero-banner flex flex-col gap-1.5">
        <div className="flex items-center gap-3">
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t('goals.title')}
          </h1>
          <span className="pill mt-1">{t('nav.soon')}</span>
        </div>
        <p className="text-ink-muted">{t('goals.subtitle')}</p>
      </section>

      <section className="card flex flex-col items-start gap-2">
        <Icon name="flag" size={32} className="text-ink-soft" />
        <h2 className="card__title">{t('goals.bodyTitle')}</h2>
        <p className="text-ink-muted">{t('goals.body')}</p>
      </section>
    </div>
  );
}
