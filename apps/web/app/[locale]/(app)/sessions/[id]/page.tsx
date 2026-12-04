"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { AlertTriangle, FileDown, MoreHorizontal, Trash2 } from "lucide-react";
import type { AnalysisReport } from "@/lib/report-types";
import { CategoryCards } from "@/components/report/category-cards";
import { InsightsPanel } from "@/components/report/insights-panel";
import { KeyMetrics } from "@/components/report/key-metrics";
import { ReportPlayer } from "@/components/report/player";
import { CategoryBars } from "@/components/report/category-bars";
import { SummaryCard } from "@/components/report/summary-card";
import { BodyTab } from "@/components/report/body-tab";
import { ObjectivesTab, type CoachingPayload } from "@/components/report/objectives-tab";
import { SlidesTab } from "@/components/report/slides-tab";
import { ScreenFlowTab } from "@/components/report/screen-flow-tab";
import type { ScreenDocument } from "@/lib/screen-flow";
import { TranscriptTab } from "@/components/report/transcript-tab";
import { TranscriptCorrection } from "@/components/report/transcript-correction";
import { VoiceTab } from "@/components/report/voice-tab";
import type { BodyPayload, SlidesPayload } from "@/lib/body-slides";
import { exportFileUrl, exportStatusUrl, exportUrl, pollPdfExport } from "@/lib/pdf-export";
import { formatTimestamp } from "@/lib/player";
import { eventsUrl, parseProgressData, sessionConsentOff, type StageProgressEvent, type StepSnapshot } from "@/lib/progress";
import { ProcessingTimeline } from "@/components/report/processing-timeline";
import { NotMeasured } from "@/components/report/not-measured";
import { PreparingPanel } from "@/components/sessions/preparing-panel";
import { WizardStepper } from "@/components/sessions/new/wizard-stepper";
import { formatClock, type DeliveryMode } from "@/lib/online";
import {
  classifyArtifactStatus,
  etaMinutes,
  ingestStepText,
  retryAfterMs,
  SessionRefresh,
  type SessionLoadResult,
} from "@/lib/session-refresh";
import { Globe, Mic, Play, Users } from "lucide-react";
import { type GoalLike } from "@/lib/report-view";
import { exportVtt, type TranscriptPayload } from "@/lib/transcript";
import type { TimelinePayload } from "@/lib/timeline";
import type { SeriesPayload } from "@/lib/voice-charts";

type SessionDetail = {
  id: string;
  title: string;
  status: string;
  context_type: string;
  delivery_mode?: string;
  source_kind?: string;
  language: string;
  slot_min: number | null;
  created_at: string;
  media?: { duration_s?: number | null; poster_ready?: boolean } | null;
  consent?: { video_analysis?: boolean } | null;
  job: null | {
    status: string;
    error: { message?: string } | null;
    created_at?: string;
    steps: StepSnapshot[];
  };
};

function isAutoConfirmed(steps: StepSnapshot[] | undefined): boolean {
  return Boolean(
    steps?.some(
      (step) =>
        step.stage === "layout_review" &&
        step.status === "succeeded" &&
        (step.detail === "confirmed_automatically" || step.message === "Confirmed automatically"),
    ),
  );
}

function isReport(value: unknown): value is AnalysisReport {
  if (!value || typeof value !== "object") return false;
  const candidate = value as AnalysisReport;
  return Boolean(candidate.overall && candidate.pillars && candidate.categories && candidate.insights);
}

export default function SessionPage() {
  const t = useTranslations("report");
  const signal = useTranslations("signal");
  const tOnline = useTranslations("online");
  const locale = useLocale();
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const sessionsPath = locale === "en" ? "/sessions" : `/${locale}/sessions`;
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [transcript, setTranscript] = useState<TranscriptPayload | null>(null);
  const [series, setSeries] = useState<Record<string, SeriesPayload | null>>({});
  const [timeline, setTimeline] = useState<TimelinePayload | null>(null);
  const [body, setBody] = useState<BodyPayload | null>(null);
  const [slides, setSlides] = useState<SlidesPayload | null>(null);
  const [screenDoc, setScreenDoc] = useState<ScreenDocument | null>(null);
  const [screensLoading, setScreensLoading] = useState(true);
  const [screensError, setScreensError] = useState(false);
  const [playhead, setPlayhead] = useState(0);
  const [goals, setGoals] = useState<GoalLike[]>([]);
  const [coaching, setCoaching] = useState<CoachingPayload | null>(null);
  const [tab, setTab] = useState<
    "categories" | "screen_flow" | "transcript" | "voice" | "timeline" | "body" | "slides" | "objectives"
  >("categories");
  const seekRef = useRef<(tStart: number) => void>(() => undefined);
  const [live, setLive] = useState<StageProgressEvent | null>(null);
  const [posterReady, setPosterReady] = useState(false);
  const [error, setError] = useState("");
  const [includeTranscript, setIncludeTranscript] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportNotice, setExportNotice] = useState("");
  const pollerRef = useRef<SessionRefresh | null>(null);
  const terminal = session?.status === "ready" || session?.status === "partial" || session?.status === "failed";

  useEffect(() => {
    let active = true;
    const sessionId = params.id;
    const loadError = t("loadError");

    async function pull(url: string, delays: number[]): Promise<unknown | undefined> {
      const response = await fetch(url, { cache: "no-store" });
      const kind = classifyArtifactStatus(response.status);
      if (kind === "rate_limited") {
        delays.push(retryAfterMs(response.headers.get("retry-after")));
        return undefined;
      }
      if (kind !== "ok") return undefined;
      try {
        return await response.json();
      } catch {
        return undefined;
      }
    }

    async function loadArtifacts(): Promise<number | null> {
      const delays: number[] = [];
      const base = `/api/stagecoach/sessions/${sessionId}`;
      const seriesNames = ["pace", "pitch", "loudness", "energy"] as const;
      const [reportBody, transcriptBody, timelineBody, coachingBody, bodyBody, slidesBody, goalsBody, ...seriesBodies] =
        await Promise.all([
          pull(`${base}/report`, delays),
          pull(`${base}/transcript`, delays),
          pull(`${base}/timeline`, delays),
          pull(`${base}/coaching`, delays),
          pull(`${base}/body`, delays),
          pull(`${base}/slides`, delays),
          pull("/api/stagecoach/goals", delays),
          ...seriesNames.map((name) => pull(`${base}/series/${name}`, delays)),
        ]);
      if (!active) return delays.length ? Math.max(...delays) : null;
      if (isReport(reportBody)) setReport(reportBody);
      if (transcriptBody && typeof transcriptBody === "object") setTranscript(transcriptBody as TranscriptPayload);
      if (timelineBody && typeof timelineBody === "object") setTimeline(timelineBody as TimelinePayload);
      if (coachingBody && typeof coachingBody === "object") setCoaching(coachingBody as CoachingPayload);
      if (bodyBody && typeof bodyBody === "object") setBody(bodyBody as BodyPayload);
      if (slidesBody && typeof slidesBody === "object") setSlides(slidesBody as SlidesPayload);
      const screensResponse = await fetch(`${base}/screens`, { cache: "no-store" });
      if (active) {
        if (screensResponse.status === 404) {
          setScreenDoc(null);
          setScreensError(false);
        } else if (!screensResponse.ok) {
          setScreensError(true);
        } else {
          setScreenDoc((await screensResponse.json()) as ScreenDocument);
          setScreensError(false);
        }
        setScreensLoading(false);
      }
      if (goalsBody && typeof goalsBody === "object") {
        const payload = goalsBody as { goals?: GoalLike[] };
        setGoals(payload.goals ?? []);
      }
      const patch: Record<string, SeriesPayload> = {};
      seriesNames.forEach((name, index) => {
        const value = seriesBodies[index];
        if (value && typeof value === "object") patch[name] = value as SeriesPayload;
      });
      if (Object.keys(patch).length) setSeries((prev) => ({ ...prev, ...patch }));
      return delays.length ? Math.max(...delays) : null;
    }

    async function loadSession(): Promise<SessionLoadResult> {
      const response = await fetch(`/api/stagecoach/sessions/${sessionId}`, { cache: "no-store" });
      if (!response.ok) {
        return {
          httpStatus: response.status,
          retryAfter: response.headers.get("retry-after"),
          session: null,
        };
      }
      const body = (await response.json()) as SessionDetail;
      return { httpStatus: response.status, retryAfter: null, session: body };
    }

    const poller = new SessionRefresh({
      loadError,
      loadSession,
      loadArtifacts,
      onSession: (body) => {
        const detail = body as SessionDetail;
        setSession(detail);
        if (detail.media?.poster_ready) setPosterReady(true);
      },
      onError: (message) => setError(message ?? ""),
    });
    pollerRef.current = poller;
    const source = new EventSource(eventsUrl(sessionId));
    source.onmessage = (message) => {
      if (!active) return;
      const event = parseProgressData(message.data);
      if (event?.type === "stage") {
        setLive(event);
        if (event.artifact === "poster") setPosterReady(true);
        if (event.duration_s != null && event.duration_s > 0) {
          setSession((prev) =>
            prev
              ? { ...prev, media: { ...prev.media, duration_s: event.duration_s ?? prev.media?.duration_s } }
              : prev,
          );
        }
      }
      poller.onEvent(event);
    };
    poller.start();
    return () => {
      active = false;
      poller.stop();
      if (pollerRef.current === poller) pollerRef.current = null;
      source.close();
    };
  }, [params.id, t]);

  async function exportPdf() {
    setExporting(true);
    setError("");
    setExportNotice("");
    try {
      const created = await fetch(exportUrl(params.id), {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ include_transcript: includeTranscript }),
      });
      if (!created.ok) throw new Error(t("exportError"));
      const body = (await created.json()) as { id: string };
      const outcome = await pollPdfExport({
        fetchStatus: async () => {
          const statusResponse = await fetch(exportStatusUrl(body.id), { cache: "no-store" });
          if (!statusResponse.ok) throw new Error(t("exportError"));
          return (await statusResponse.json()) as { status: string };
        },
      });
      if (outcome === "ready") {
        window.location.assign(exportFileUrl(body.id));
        return;
      }
      if (outcome === "failed") throw new Error(t("exportError"));
      setExportNotice(t("exportStillPreparing"));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("exportError"));
    } finally {
      setExporting(false);
    }
  }

  async function reanalyseAudio() {
    const created = await fetch(`/api/stagecoach/sessions/${params.id}/reanalyse-layout`, { method: "POST" });
    if (!created.ok) {
      setError(t("failedHelp"));
      return;
    }
    const accepted = await fetch(`/api/stagecoach/sessions/${params.id}/layout/accept`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ audio_only: true }),
    });
    if (!accepted.ok) {
      setError(t("failedHelp"));
      return;
    }
    setReport(null);
    setSession((prev) => (prev ? { ...prev, status: "processing" } : prev));
    pollerRef.current?.wake();
  }

  async function remove() {
    if (!window.confirm(t("deleteConfirm"))) return;
    const response = await fetch(`/api/stagecoach/sessions/${params.id}`, { method: "DELETE" });
    if (!response.ok) {
      setError(t("deleteError"));
      return;
    }
    router.push(sessionsPath);
  }

  if (!session && !error) {
    return <SessionSkeleton />;
  }

  const showPrepare =
    session?.status === "preparing" ||
    session?.status === "layout_review" ||
    (session?.status === "failed" && !report);
  const durationS = session?.media?.duration_s ?? report?.media?.duration_s ?? null;
  const runningIngest = session?.job?.steps?.find((step) => step.stage === "ingest" && step.status === "running");
  const prepActivity = ingestStepText(
    live?.stage === "ingest" && live.message ? live.message : runningIngest?.message,
    (key) => tOnline(key),
  );
  const durationMin = durationS ? durationS / 60 : null;
  const slotLabel =
    session?.slot_min && durationMin
      ? `${session.slot_min} ${t("minutes")} → ${durationMin.toFixed(1)} ${t("minutes")}`
      : null;
  const autoConfirmed = isAutoConfirmed(session?.job?.steps);
  const consentOff = session ? sessionConsentOff(session) : false;
  const layoutDone =
    Boolean(session?.job?.steps?.some((step) => step.stage === "layout_review" && (step.status === "succeeded" || step.status === "skipped"))) ||
    session?.status === "processing" ||
    session?.status === "ready" ||
    session?.status === "partial";

  if (error && !session) {
    return (
      <section className="cs-alert cs-alert-critical k-clear-ask" role="alert" data-testid="report-load-error">
        <div className="cs-alert-body">
          <h1 className="cs-alert-title">{signal("loadReportTitle")}</h1>
          <p>{error || signal("loadReportBody")}</p>
          <div className="k-row">
            <button type="button" className="cs-button cs-button-primary" onClick={() => window.location.reload()}>
              {signal("tryAgain")}
            </button>
            <button type="button" className="cs-button cs-button-ghost" onClick={() => router.push(sessionsPath)}>
              {signal("backToSessions")}
            </button>
          </div>
        </div>
      </section>
    );
  }

  return (
    <div className="container mx-auto space-y-8 px-4 py-8">
      {session?.delivery_mode && session.delivery_mode !== "stage" && (showPrepare || session.status === "processing") && (
        <WizardStepper
          mode={session.delivery_mode as DeliveryMode}
          current="layout"
          layoutDone={layoutDone}
          autoConfirmed={autoConfirmed}
          consentOff={consentOff}
          onSelect={(id) => {
            const setup = `${locale === "en" ? "" : `/${locale}`}/sessions/new`;
            if (id === "where") router.push(`${setup}?step=where&mode=${session.delivery_mode}`);
            if (id === "recording") router.push(`${setup}?step=recording&mode=${session.delivery_mode}`);
            if (id === "layout" && session) router.push(`${sessionsPath}/${session.id}/layout`);
          }}
        />
      )}
      <div className="k-page-head flex items-start justify-between gap-4">
        <div className="min-w-0">
          <button
            type="button"
            onClick={() => router.push(sessionsPath)}
            className="mb-3 text-sm text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            ← {t("back")}
          </button>
          <h1 className="break-words text-3xl font-bold">{session?.title}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
            {session?.delivery_mode && session.delivery_mode !== "stage" && (
              <ModeBadge
                mode={session.delivery_mode as DeliveryMode}
                kinds={report?.layout_summary?.kinds}
                camera={report?.layout_summary?.camera_visible_ratio}
                screen={report?.layout_summary?.screen_visible_ratio}
                compact={showPrepare || !report}
                consentOff={consentOff}
              />
            )}
            <p className="s-label">
              {sessionMeta(session?.created_at, locale, durationS, session?.language)}
              {slotLabel ? ` · ${t("slotVsActual")}: ${slotLabel}` : ""}
              {report?.overall.partial ? ` · ${t("partial")}` : ""}
            </p>
          </div>
        </div>
        {!showPrepare && session?.delivery_mode && session.delivery_mode !== "stage" && (
          <ReportMenu
            exporting={exporting}
            includeTranscript={includeTranscript}
            onIncludeTranscript={setIncludeTranscript}
            onExport={() => void exportPdf()}
            onChangeLayout={() => router.push(`${sessionsPath}/${session.id}/layout?edit=1&f6=1`)}
            onAudio={() => void reanalyseAudio()}
            onDelete={() => void remove()}
          />
        )}
        {!showPrepare && (!session?.delivery_mode || session.delivery_mode === "stage") && (
        <div className="flex flex-col items-end gap-2">
          {report && (
            <div className="flex flex-wrap items-center gap-2">
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  data-testid="include-transcript"
                  checked={includeTranscript}
                  onChange={(event) => setIncludeTranscript(event.target.checked)}
                />
                {t("includeTranscript")}
              </label>
              <button
                type="button"
                data-testid="export-pdf"
                onClick={() => void exportPdf()}
                disabled={exporting}
                className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <FileDown className="h-4 w-4" aria-hidden="true" />
                {exporting ? t("exportQueued") : t("exportPdf")}
              </button>
            </div>
          )}
        <button
          type="button"
          data-testid="delete-session"
          onClick={remove}
          className="inline-flex items-center gap-2 rounded-md border border-destructive/40 px-3 py-2 text-sm text-destructive hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <Trash2 className="h-4 w-4" aria-hidden="true" /> {t("delete")}
        </button>
        </div>
        )}
      </div>

      {error && (
        <div role="alert" className="rounded-md bg-destructive/10 p-4 text-destructive">
          {error}
        </div>
      )}
      {exportNotice && (
        <div role="status" data-testid="export-notice" className="rounded-md bg-muted p-4 text-sm text-muted-foreground">
          {exportNotice}
        </div>
      )}

      {showPrepare && session && (
        <PreparingPanel
          title={session.title}
          posterUrl={posterReady ? `/api/stagecoach/sessions/${session.id}/poster` : null}
          onPosterError={() => setPosterReady(false)}
          durationS={durationS}
          steps={session.job?.steps ?? []}
          startedAt={session.job?.created_at ?? session.created_at}
          activity={prepActivity}
          etaMinutes={live?.stage === "ingest" ? etaMinutes(live.eta_s) : null}
          failed={session.status === "failed" ? session.job?.error?.message || "unreadable" : null}
          skipReview={autoConfirmed}
        />
      )}

      {session?.status === "layout_review" && (
        <div role="status" className="rounded-[var(--radius-sm)] border border-[color:var(--line-strong)] p-4">
          <a href={`${sessionsPath}/${session.id}/layout`} className="text-xs uppercase tracking-[0.08em]">
            {tOnline("checkTheLayout")}
          </a>
          <p className="mt-2 text-sm text-[color:var(--text-secondary)]">{tOnline("layoutWaiting")}</p>
        </div>
      )}

      {!terminal && session && !showPrepare && (
        <ProcessingTimeline
          steps={session.job?.steps ?? []}
          live={live}
          startedAt={session.job?.created_at ?? session.created_at}
          deliveryMode={session.delivery_mode}
          sourceKind={session.source_kind}
          sessionStatus={session.status}
          autoConfirmed={autoConfirmed}
          consentOff={consentOff}
        />
      )}

      {terminal && session && !showPrepare && (
        <ProcessingTimeline
          mode="notes"
          steps={session.job?.steps ?? []}
          live={live}
          startedAt={null}
        />
      )}

      {session?.status === "failed" && !showPrepare && (
        <section className="rounded-lg border border-destructive/40 bg-destructive/10 p-6">
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="h-5 w-5" /> {t("failed")}
          </div>
          <p className="mt-2 text-sm">{session.job?.error?.message || t("failedHelp")}</p>
        </section>
      )}

      {report && !showPrepare && (
        <div data-testid="report" className="space-y-8">
          {session?.delivery_mode && session.delivery_mode !== "stage" && (
            <section className="rounded-[var(--radius-sm)] border border-[color:var(--line)] p-4">
              <button
                type="button"
                data-testid="change-layout-card"
                onClick={() => router.push(`${sessionsPath}/${session.id}/layout?edit=1&f6=1`)}
                className="text-xs uppercase tracking-[0.08em]"
              >
                {t("changeLayout")}
              </button>
              <p className="mt-2 text-sm text-[color:var(--text-secondary)]">{t("changeLayoutHelp")}</p>
            </section>
          )}
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
            <SummaryCard report={report} />
            <CategoryBars report={report} goals={goals} />
          </div>
          <InsightsPanel report={report} onSeek={(time) => seekRef.current(time)} />
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
            <ReportPlayer
              sessionId={params.id}
              evidence={report.evidence ?? []}
              captionsVtt={transcript ? exportVtt(transcript) : undefined}
              captionLang={transcript?.language || locale}
              seekRef={seekRef}
              timeline={timeline}
              onTime={setPlayhead}
            />
            <KeyMetrics report={report} />
          </div>
          <NotMeasured
            report={report}
            rerunHref={
              session?.delivery_mode && session.delivery_mode !== "stage"
                ? `${sessionsPath}/${session.id}/layout?edit=1&f6=1`
                : null
            }
          />
          <div>
            <div role="tablist" aria-label={t("tabs")} className="cs-tabs mb-4">
              {(session?.delivery_mode && session.delivery_mode !== "stage"
                ? (["categories", "screen_flow", "transcript", "voice", "timeline", "objectives"] as const)
                : (["categories", "transcript", "voice", "timeline", "body", "slides", "objectives"] as const)
              ).map((id) => (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={tab === id}
                  onClick={() => setTab(id)}
                  className="cs-tab"
                >
                  {id === "screen_flow"
                    ? tOnline("screenFlow.tab")
                    : t(
                        id === "categories"
                          ? "categories"
                          : id === "transcript"
                            ? "transcript"
                            : id === "voice"
                              ? "voiceTab"
                              : id === "timeline"
                                ? "timeline"
                                : id === "body"
                                  ? "bodyTab"
                                  : id === "slides"
                                    ? "slidesTab"
                                    : "objectivesTab",
                      )}
                </button>
              ))}
            </div>
            {tab === "categories" && (
              <CategoryCards report={report} onSeek={(time) => seekRef.current(time)} />
            )}
            {tab === "screen_flow" && (
              <ScreenFlowTab
                report={report}
                document={screenDoc}
                loading={screensLoading}
                error={screensError}
                sessionStatus={session?.status}
                steps={session?.job?.steps}
                deckSlides={slides?.slides}
                playhead={playhead}
                sessionId={params.id}
                layoutHref={`${sessionsPath}/${params.id}/layout`}
                onSeek={(time) => {
                  setPlayhead(time);
                  seekRef.current(time);
                  document.getElementById("report-player")?.scrollIntoView({ behavior: "smooth" });
                }}
                onRetry={() => {
                  setScreensLoading(true);
                  setScreensError(false);
                  void fetch(`/api/stagecoach/sessions/${params.id}/screens`, { cache: "no-store" }).then(async (response) => {
                    if (response.status === 404) {
                      setScreenDoc(null);
                      setScreensError(false);
                    } else if (!response.ok) {
                      setScreensError(true);
                    } else {
                      setScreenDoc((await response.json()) as ScreenDocument);
                      setScreensError(false);
                    }
                    setScreensLoading(false);
                  });
                }}
              />
            )}
            {tab === "transcript" && (
              <>
                <TranscriptTab payload={transcript} onSeek={(time) => seekRef.current(time)} />
                <TranscriptCorrection sessionId={params.id} />
              </>
            )}
            {tab === "voice" && (
              <VoiceTab
                transcript={transcript}
                contextType={session?.context_type ?? report.session?.context_type}
                pace={series.pace ?? null}
                pitch={series.pitch ?? null}
                loudness={series.loudness ?? null}
                energy={series.energy ?? null}
                onSeek={(time) => seekRef.current(time)}
              />
            )}
            {tab === "body" && <BodyTab payload={body} onSeek={(time) => seekRef.current(time)} />}
            {tab === "objectives" && <ObjectivesTab payload={coaching} />}
            {tab === "slides" && (
              <SlidesTab
                sessionId={params.id}
                payload={slides}
                onSeek={(time) => seekRef.current(time)}
              />
            )}
            {tab === "timeline" && (
              <div data-testid="timeline-tab">
                <p className="mb-3 text-sm text-muted-foreground">{t("timelineTabHint")}</p>
                <table className="w-full text-sm">
                  <caption className="sr-only">{t("timeline")}</caption>
                  <thead>
                    <tr>
                      <th className="text-left">{t("timeline")}</th>
                      <th className="text-left">{t("evidence")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(timeline?.lanes ?? []).flatMap((lane) =>
                      lane.items.map((item, index) => (
                        <tr key={`${lane.id}-${index}`}>
                          <td>{lane.id.replaceAll("_", " ")}</td>
                          <td>
                            <button
                              type="button"
                              className="text-primary underline"
                              onClick={() => seekRef.current(item.t_start)}
                            >
                              ▶ {formatTimestamp(item.t_start)} {item.label}
                            </button>
                          </td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function sessionMeta(
  createdAt: string | undefined,
  locale: string,
  durationS?: number | null,
  language?: string | null,
): string {
  const parts: string[] = [];
  if (createdAt) {
    parts.push(new Intl.DateTimeFormat(locale, { day: "2-digit", month: "short", year: "numeric" }).format(new Date(createdAt)));
  }
  if (durationS) parts.push(formatClock(durationS));
  if (language) parts.push(language.replace("pt-BR", "PT-BR").toUpperCase());
  return parts.join(" · ");
}

function SessionSkeleton() {
  return (
    <div className="container mx-auto space-y-8 px-4 py-8" data-testid="session-skeleton">
      <div className="h-4 w-24 bg-[color:var(--bg-muted)]" />
      <div className="h-10 w-72 bg-[color:var(--bg-muted)]" />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_400px]">
        <div className="aspect-video bg-[color:var(--bg-muted)]" />
        <div className="h-64 bg-[color:var(--bg-muted)]" />
      </div>
    </div>
  );
}

function ModeBadge({
  mode,
  kinds,
  camera,
  screen,
  compact = false,
  consentOff = false,
}: {
  mode: DeliveryMode;
  kinds?: string[];
  camera?: number | null;
  screen?: number | null;
  compact?: boolean;
  consentOff?: boolean;
}) {
  const Icon = mode === "stage" ? Mic : mode === "webinar" ? Users : mode === "online_talk" ? Globe : Play;
  const hasCamera = (camera ?? 0) > 0 || kinds?.some((kind) => kind.includes("camera") || kind === "composite");
  const hasScreen = (screen ?? 0) > 0 || kinds?.some((kind) => kind.includes("screen") || kind === "composite");
  const t = useTranslations("online");
  const half = consentOff
    ? t("setupAudio")
    : hasCamera && hasScreen
      ? t("composition.cameraScreen")
      : hasCamera
        ? t("composition.camera")
        : hasScreen
          ? t("composition.screen")
          : t("composition.none");
  const label = t(`modes.${mode}.title`);
  return (
    <span
      className="inline-flex items-center gap-2 rounded-full border border-[color:var(--sc-control-edge)] px-3 py-1 text-[13px] font-medium text-[color:var(--text-strong)]"
      aria-label={compact ? `Mode: ${label.toLowerCase()}` : `Mode: ${label.toLowerCase()}, ${half.toLowerCase()}`}
    >
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      {compact ? label : `${label} · ${half}`}
    </span>
  );
}

function ReportMenu({
  exporting,
  includeTranscript,
  onIncludeTranscript,
  onExport,
  onChangeLayout,
  onAudio,
  onDelete,
}: {
  exporting: boolean;
  includeTranscript: boolean;
  onIncludeTranscript: (value: boolean) => void;
  onExport: () => void;
  onChangeLayout: () => void;
  onAudio: () => void;
  onDelete: () => void;
}) {
  const t = useTranslations("report");
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    function onPointer(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="relative shrink-0" ref={rootRef}>
      <button
        type="button"
        data-testid="report-menu"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={t("moreActions")}
        onClick={() => setOpen((value) => !value)}
        className="inline-flex h-11 w-11 items-center justify-center rounded-[var(--radius-sm)] border border-[color:var(--line-strong)]"
      >
        <MoreHorizontal className="h-4 w-4" aria-hidden="true" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-20 mt-2 w-64 border border-[color:var(--line-strong)] bg-[color:var(--bg)] p-1">
          <label className="flex items-center gap-2 px-3 py-2 text-sm">
            <input
              type="checkbox"
              data-testid="include-transcript"
              checked={includeTranscript}
              onChange={(event) => onIncludeTranscript(event.target.checked)}
            />
            {t("includeTranscript")}
          </label>
          <button type="button" role="menuitem" data-testid="export-pdf" disabled={exporting} onClick={onExport} className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm">
            <FileDown className="h-4 w-4" aria-hidden="true" />
            {exporting ? t("exportQueued") : t("exportPdf")}
          </button>
          <button type="button" role="menuitem" data-testid="change-layout" onClick={onChangeLayout} className="block w-full px-3 py-2 text-left text-sm">
            {t("changeLayout")}
          </button>
          <button type="button" role="menuitem" data-testid="reanalyse-audio" onClick={onAudio} className="block w-full px-3 py-2 text-left text-sm">
            {t("reanalyseAudio")}
          </button>
          <button type="button" role="menuitem" data-testid="delete-session" onClick={onDelete} className="block w-full px-3 py-2 text-left text-sm text-[color:var(--status-critical)]">
            <Trash2 className="mr-2 inline h-4 w-4" aria-hidden="true" />
            {t("deleteSession")}
          </button>
        </div>
      )}
    </div>
  );
}
