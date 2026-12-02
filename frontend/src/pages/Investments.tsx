import { Icon } from '../components/Icon';
import { useT } from '../lib/i18n';

/** Phase 5 placeholder: the Investments domain (holdings, pricing) is not built yet. */
export default function Investments() {
  const t = useT();

  return (
    <div className="flex flex-col gap-4">
      <section className="hero-banner flex flex-col gap-1.5">
        <div className="flex items-center gap-3">
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t('investments.title')}
          </h1>
          <span className="pill mt-1">{t('nav.soon')}</span>
        </div>
        <p className="text-ink-muted">{t('investments.subtitle')}</p>
      </section>

      <section className="card flex flex-col items-start gap-2">
        <Icon name="monitoring" size={32} className="text-ink-soft" />
        <h2 className="card__title">{t('investments.bodyTitle')}</h2>
        <p className="text-ink-muted">{t('investments.body')}</p>
      </section>
    </div>
  );
}
