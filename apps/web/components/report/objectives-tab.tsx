"use client";

import { useTranslations } from "next-intl";

export type ObjectiveStatus = "met" | "partial" | "not_met" | "na";

export type ObjectiveResult = {
  objective_id: string;
  check_type?: string;
  status: ObjectiveStatus;
  score: number | null;
  evidence?: string[];
  t_start?: number | null;
  slides?: Array<{ slide: string; status: ObjectiveStatus; evidence?: string }>;
};

export type CoachingPayload = {
  objectives: Array<{ id?: string; text?: string; check_type?: string }>;
  objective_results?: ObjectiveResult[];
  objectives_score?: number | null;
  planned_vs_actual: Array<{
    section: string;
    planned_min: number | null;
    actual_min: number | null;
    note?: string;
  }>;
  rehearsal_progress: {
    ready: boolean;
    reason?: string;
    rehearsal_count?: number;
    objectives: Array<{ objective_id: string; history: Array<{ status: string; score: number | null }> }>;
  };
  baseline: {
    ready: boolean;
    n_sessions?: number;
    reason?: string;
  };
  badges: Array<{
    metric_id: string;
    z: number | null;
    population_score: number | null;
    kept_score: number | null;
    n: number;
  }>;
};

function minutes(value: number | null): string {
  if (value == null || Number.isNaN(value)) return "—";
  return value.toFixed(1);
}

const STATUS_CLASS: Record<ObjectiveStatus, string> = {
  met: "border-primary text-primary",
  partial: "border-current",
  not_met: "border-destructive text-destructive",
  na: "border-current text-muted-foreground",
};

function StatusChip({ status, label }: { status: ObjectiveStatus; label: string }) {
  return (
    <span
      data-testid="objective-status"
      data-status={status}
      className={`ml-2 inline-block rounded-full border px-2 py-0.5 text-xs ${STATUS_CLASS[status] ?? ""}`}
    >
      {label}
    </span>
  );
}

export function ObjectivesTab({ payload }: { payload: CoachingPayload | null }) {
  const t = useTranslations("report");
  if (!payload) {
    return <p className="text-sm text-muted-foreground">{t("objectivesEmpty")}</p>;
  }
  const results = new Map((payload.objective_results ?? []).map((row) => [row.objective_id, row]));
  const scored = results.size > 0;
  const score = payload.objectives_score;
  const statusLabel = (status: ObjectiveStatus) => t(`objectiveStatus_${status}`);
  return (
    <div data-testid="objectives-tab" className="space-y-6">
      <section>
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-semibold">{t("objectivesTab")}</h2>
          {scored ? (
            <p className="text-sm" data-testid="objectives-score" title={t("objectivesScoreHint")}>
              <span className="text-muted-foreground">{t("objectivesScore")}: </span>
              <span className="font-semibold">{score == null ? t("na") : `${Math.round(score * 100)}%`}</span>
            </p>
          ) : null}
        </div>
        {payload.objectives.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("objectivesEmpty")}</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {payload.objectives.map((item) => {
              const result = item.id ? results.get(item.id) : undefined;
              return (
                <li key={item.id || item.text} className="rounded-md border px-3 py-2" data-testid="objective-row">
                  <div>
                    <span className="font-medium">{item.text}</span>
                    {result ? <StatusChip status={result.status} label={statusLabel(result.status)} /> : null}
                    {item.check_type ? (
                      <span className="ml-2 text-muted-foreground">{item.check_type}</span>
                    ) : null}
                  </div>
                  {result && ((result.evidence?.length ?? 0) > 0 || (result.slides?.length ?? 0) > 0) ? (
                    <details className="mt-1">
                      <summary className="cursor-pointer text-xs text-muted-foreground">
                        ▶ {t("objectiveEvidence")}
                      </summary>
                      <ul className="mt-1 space-y-0.5 pl-4 text-xs text-muted-foreground">
                        {(result.evidence ?? []).map((line, index) => (
                          <li key={`${index}-${line}`}>{line}</li>
                        ))}
                        {(result.slides ?? []).map((slide) => (
                          <li key={`slide-${slide.slide}`}>
                            {t("slidesTab")} {slide.slide}: {statusLabel(slide.status)}
                            {slide.evidence ? ` (${slide.evidence})` : ""}
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
        {payload.objectives.length > 0 && !scored ? (
          <p className="mt-2 text-xs text-muted-foreground">{t("objectivesPending")}</p>
        ) : null}
        {scored ? <p className="mt-2 text-xs text-muted-foreground">{t("objectivesScoreHint")}</p> : null}
      </section>
      <section>
        <h2 className="mb-2 text-lg font-semibold">{t("plannedVsActual")}</h2>
        {payload.planned_vs_actual.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("plannedEmpty")}</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className="py-1 text-left">{t("section")}</th>
                <th className="py-1 text-left">{t("planned")}</th>
                <th className="py-1 text-left">{t("actual")}</th>
              </tr>
            </thead>
            <tbody>
              {payload.planned_vs_actual.map((row) => (
                <tr key={row.section}>
                  <td className="py-1">{row.section}</td>
                  <td className="py-1">{minutes(row.planned_min)}</td>
                  <td className="py-1">{row.actual_min == null ? t("actualPending") : minutes(row.actual_min)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <section>
        <h2 className="mb-2 text-lg font-semibold">{t("rehearsalProgress")}</h2>
        {payload.rehearsal_progress.ready ? (
          <ul className="space-y-1 text-sm">
            {payload.rehearsal_progress.objectives.map((item) => (
              <li key={item.objective_id}>
                {item.objective_id}: {item.history.map((step) => step.status).join(" → ")}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            {payload.rehearsal_progress.reason || t("rehearsalWaiting")}
          </p>
        )}
      </section>
      <section data-testid="baseline-panel">
        <h2 className="mb-2 text-lg font-semibold">{t("baselineTitle")}</h2>
        {payload.baseline.ready ? (
          <ul className="space-y-1 text-sm">
            {payload.badges.map((badge) => (
              <li key={badge.metric_id} data-testid="baseline-badge">
                {badge.metric_id}: z={badge.z == null ? t("na") : badge.z.toFixed(2)} · {t("populationScore")}{" "}
                {badge.kept_score ?? badge.population_score ?? t("na")}
              </li>
            ))}
            {payload.badges.length === 0 ? (
              <li className="text-muted-foreground">{t("baselineNoOverlap")}</li>
            ) : null}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            {payload.baseline.reason || t("baselinePending")} ({payload.baseline.n_sessions ?? 0}/3)
          </p>
        )}
      </section>
    </div>
  );
}
