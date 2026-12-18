"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { GoalsPanel } from "@/components/trends/goals-panel";
import { CONTEXT_TYPES } from "@/lib/prep-form";
import { readJsonResponse, sparklinePath, trendsQuery, type TrendsPayload } from "@/lib/trends";

export default function TrendsPage() {
  const t = useTranslations("trends");
  const report = useTranslations("report");
  const plan = useTranslations("planForm");
  const [data, setData] = useState<TrendsPayload | null>(null);
  // The error is keyed by the query that produced it, so changing a filter hides a
  // stale error during render instead of clearing it synchronously in the effect.
  const [failure, setFailure] = useState<{ url: string; message: string } | null>(null);
  const [context, setContext] = useState("");
  const [language, setLanguage] = useState("");
  const [metric, setMetric] = useState("");

  const url = trendsQuery({
    context: context || undefined,
    language: language || undefined,
    metric: metric || undefined,
  });
  const error = failure?.url === url ? failure.message : "";

  useEffect(() => {
    let active = true;
    void fetch(url, { cache: "no-store" })
      .then((response) => readJsonResponse<TrendsPayload>(response, t("loadError")))
      .then((body) => {
        if (!active) return;
        setData(body);
        setFailure(null);
      })
      .catch(() => {
        if (active) setFailure({ url, message: t("loadError") });
      });
    return () => {
      active = false;
    };
  }, [url, t]);

  return (
    <div className="container mx-auto max-w-4xl px-4 py-8" data-testid="trends-page">
      <h1 className="mb-2 text-3xl font-bold">{t("heading")}</h1>
      <p className="mb-6 text-sm text-muted-foreground">{t("intro")}</p>
      <div className="mb-8">
        <GoalsPanel />
      </div>
      <div className="cs-panel mb-6">
        <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-sm font-medium">
          {t("context")}
          <select
            value={context}
            onChange={(event) => setContext(event.target.value)}
            className="cs-field mt-1"
            data-testid="trends-context"
          >
            <option value="">{t("any")}</option>
            {CONTEXT_TYPES.map((type) => (
              <option key={type} value={type}>
                {plan(`contexts.${type}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm font-medium">
          {t("language")}
          <select
            value={language}
            onChange={(event) => setLanguage(event.target.value)}
            className="cs-field mt-1"
          >
            <option value="">{t("any")}</option>
            <option value="en">English</option>
            <option value="pt-BR">Português</option>
          </select>
        </label>
        <label className="text-sm font-medium">
          {t("metric")}
          <select
            value={metric}
            onChange={(event) => setMetric(event.target.value)}
            className="cs-field mt-1"
          >
            <option value="">{t("overall")}</option>
            <option value="pp_wpm">{report("keyMetrics.pp_wpm")}</option>
            <option value="fl_filler_sounds_per_min">{report("keyMetrics.fl_filler_sounds_per_min")}</option>
            <option value="tm_pct_of_slot">{report("keyMetrics.tm_pct_of_slot")}</option>
          </select>
        </label>
        </div>
      </div>

      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}

      {data ? (
        <div className="space-y-6">
          <div data-testid="trends-sparkline" className="rounded-lg border p-4">
            <h2 className="mb-2 text-sm font-semibold">{t("sparkline")}</h2>
            {data.sparkline.length ? (
              <svg viewBox="0 0 120 32" className="h-10 w-40" role="img" aria-label={t("sparkline")}>
                <path d={sparklinePath(data.sparkline)} fill="none" className="stroke-primary" strokeWidth="2" />
              </svg>
            ) : (
              <p className="text-sm text-muted-foreground">{t("empty")}</p>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-lg border p-4" data-testid="trends-improved">
              <h2 className="text-sm font-semibold">{t("mostImproved")}</h2>
              <p className="cs-nums text-sm text-muted-foreground">
                {data.most_improved
                  ? `${data.most_improved.from} → ${data.most_improved.to}`
                  : t("empty")}
              </p>
            </div>
            <div className="rounded-lg border p-4" data-testid="trends-attention">
              <h2 className="text-sm font-semibold">{t("needsAttention")}</h2>
              <p className="text-sm text-muted-foreground">
                {data.needs_attention
                  ? `${data.needs_attention.from} → ${data.needs_attention.to}`
                  : t("empty")}
              </p>
            </div>
          </div>
          <table className="w-full text-sm" data-testid="trends-table">
            <thead>
              <tr className="border-b text-left">
                <th className="py-2">{t("session")}</th>
                <th className="py-2">{t("value")}</th>
                <th className="py-2">{t("status")}</th>
              </tr>
            </thead>
            <tbody>
              {data.series.map((row) => (
                <tr key={row.session_id} className="border-b last:border-0">
                  <td className="py-2">{row.title || row.session_id}</td>
                  <td className="py-2">{row.value ?? row.overall ?? "—"}</td>
                  <td className="py-2">
                    {row.comparable ? t("comparable") : `${t("notComparable")}: ${row.reason}`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
