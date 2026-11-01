import { ApiError } from '../api/client';
import type { Evaluation } from '../api/types';
import { Async } from '../components/Async';
import { ConfusionMatrix } from '../components/ConfusionMatrix';
import { Icon } from '../components/Icon';
import { PerClassTable } from '../components/PerClassTable';
import { useEvaluation } from '../hooks/useEvaluation';
import { useI18n, useFormat, useT } from '../lib/i18n';

const TRAIN_COMMAND = 'python -m app.scripts.train_classifier';

function Score({ label, value, hint }: { label: string; value: number; hint: string }) {
  const format = useFormat();
  return (
    <div className="card flex flex-col gap-1">
      <span className="metric__label">{label}</span>
      <span className="text-5xl leading-10 font-semibold tracking-tight text-primary">
        {format.percent(value * 100)}
      </span>
      <span className="card__sub">{hint}</span>
    </div>
  );
}

function EvaluationView({ evaluation }: { evaluation: Evaluation }) {
  const { t, format } = useI18n();
  const { metrics } = evaluation;
  /** Falls back to the raw algorithm id when no translation is registered. */
  const algorithmKey = `model.algorithms.${evaluation.algorithm}`;
  const algorithm = t(algorithmKey);
  const algorithmLabel = algorithm === algorithmKey ? evaluation.algorithm : algorithm;
  return (
    <>
      <section className="card flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="mb-1.5">
            <span className="pill pill--positive">{t('model.active')}</span>
          </div>
          <h2 className="card__title">
            {evaluation.version_tag} · {algorithmLabel}
          </h2>
          <p className="card__sub">
            {t('model.trainedAt', { date: format.dateTime(evaluation.trained_at) })}
          </p>
        </div>
        <dl className="flex flex-wrap gap-8">
          <div>
            <dt className="text-xs text-ink-soft">{t('model.labelled')}</dt>
            <dd className="text-2xl font-semibold tabular-nums text-primary">
              {evaluation.dataset_size}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-ink-soft">{t('model.trainTest')}</dt>
            <dd className="text-2xl font-semibold tabular-nums text-primary">
              {metrics.n_train} / {metrics.n_test}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-ink-soft">{t('model.seed')}</dt>
            <dd className="text-2xl font-semibold tabular-nums text-primary">{metrics.seed}</dd>
          </div>
        </dl>
      </section>

      <section
        className="grid grid-cols-3 gap-4 max-[720px]:grid-cols-1"
        aria-label={t('model.headlineAria')}
      >
        <Score label={t('model.macroF1')} value={metrics.macro_f1} hint={t('model.macroF1Hint')} />
        <Score
          label={t('model.accuracy')}
          value={metrics.accuracy}
          hint={t('model.accuracyHint')}
        />
        <Score
          label={t('model.weightedF1')}
          value={metrics.weighted_f1}
          hint={t('model.weightedF1Hint')}
        />
      </section>

      {metrics.warnings.length > 0 && (
        <section
          className="flex items-start gap-3 rounded-2xl border border-warning-line bg-warning-bg px-4 py-3.5"
          aria-label={t('model.warningsAria')}
        >
          <Icon name="warning" size={20} className="text-amber-600" />
          <ul className="flex flex-col gap-1 text-sm text-ink">
            {metrics.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </section>
      )}

      <PerClassTable classes={metrics.per_class} />
      <ConfusionMatrix data={metrics.confusion_matrix} />
    </>
  );
}

function NoModel() {
  const t = useT();
  return (
    <section className="card flex flex-col items-start gap-2">
      <Icon name="model_training" size={32} className="text-ink-soft" />
      <h2 className="card__title">{t('model.noModel.title')}</h2>
      <p className="text-ink-muted">{t('model.noModel.body')}</p>
      <code className="inline-block rounded-xl bg-primary px-3 py-2 font-mono text-sm text-white">
        {TRAIN_COMMAND}
      </code>
    </section>
  );
}

export default function ModelEval() {
  const t = useT();
  const query = useEvaluation();
  const noModel = query.error instanceof ApiError && query.error.code === 'NO_ACTIVE_MODEL';

  return (
    <div className="flex flex-col gap-4">
      <section>
        <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
          {t('model.title')}
        </h1>
        <p className="text-ink-muted">{t('model.subtitle')}</p>
      </section>
      {noModel ? (
        <NoModel />
      ) : (
        <Async query={query} minHeight={320} className="flex flex-col gap-4">
          {(evaluation) => <EvaluationView evaluation={evaluation} />}
        </Async>
      )}
    </div>
  );
}
