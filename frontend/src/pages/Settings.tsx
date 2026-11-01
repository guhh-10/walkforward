import { Select } from '../components/Select';
import { LANGUAGES, useI18n, type Language } from '../lib/i18n';

export default function Settings() {
  const { t, language, setLanguage } = useI18n();

  return (
    <div className="flex flex-col gap-4">
      <section className="flex flex-col gap-1.5">
        <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
          {t('settings.title')}
        </h1>
        <p className="text-ink-muted">{t('settings.subtitle')}</p>
      </section>

      <section className="card">
        <div className="card__head">
          <div>
            <h2 className="card__title">{t('settings.language.section')}</h2>
            <p className="card__sub">{t('settings.language.description')}</p>
          </div>
        </div>
        <div className="max-w-xs">
          <Select
            label={t('settings.language.label')}
            value={language}
            options={LANGUAGES.map((option) => ({
              value: option.value,
              label: t(option.labelKey),
            }))}
            searchable={false}
            onChange={(value) => setLanguage(value as Language)}
          />
        </div>
      </section>
    </div>
  );
}
