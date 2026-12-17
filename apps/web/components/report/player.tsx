"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type MutableRefObject } from "react";
import { useTranslations } from "next-intl";
import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import type { ReportEvidence } from "@/lib/report-types";
import {
  evidenceSeekTime,
  formatTimestamp,
  nextMarker,
  playbackProxyUrl,
  playerCommand,
  previousMarker,
  SKIP_S,
} from "@/lib/player";
import { laneMarkers, type TimelinePayload } from "@/lib/timeline";
import { isSessionWideEvidence } from "@/lib/report-view";
import { ReportTimeline } from "@/components/report/timeline";

type PlayerProps = {
  sessionId: string;
  evidence: ReportEvidence[];
  captionsVtt?: string;
  captionLang?: string;
  seekRef: MutableRefObject<(tStart: number) => void>;
  timeline?: TimelinePayload | null;
  onTime?: (time: number) => void;
};

export function ReportPlayer({
  sessionId,
  evidence,
  captionsVtt,
  captionLang = "en",
  seekRef,
  timeline = null,
  onTime,
}: PlayerProps) {
  const t = useTranslations("report");
  const mediaRef = useRef<HTMLVideoElement>(null);
  const [src, setSrc] = useState(`/api/stagecoach/sessions/${sessionId}/media`);
  const [error, setError] = useState("");
  const [mediaReady, setMediaReady] = useState(false);
  const [paused, setPaused] = useState(true);
  const [duration, setDuration] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);
  const [focusedLaneId, setFocusedLaneId] = useState<string | null>(null);

  const evidenceMarkers = useMemo(
    () => evidence.map((item) => ({ id: item.id, t: item.t_start })),
    [evidence],
  );
  const focusedLane = timeline?.lanes.find((lane) => lane.id === focusedLaneId);
  const markers = focusedLane ? laneMarkers(focusedLane) : evidenceMarkers;

  function applySeek(time: number) {
    const el = mediaRef.current;
    if (!el) return;
    el.currentTime = Math.max(0, time);
    void el.play();
  }

  function seekEvidence(tStart: number) {
    applySeek(evidenceSeekTime(tStart));
  }

  useEffect(() => {
    seekRef.current = seekEvidence;
  });

  useEffect(() => {
    let active = true;
    async function loadPlayback() {
      try {
        const response = await fetch(`/api/stagecoach/sessions/${sessionId}/media/playback`, {
          cache: "no-store",
        });
        if (!response.ok) return;
        const body = (await response.json()) as { url?: string };
        if (active) setSrc(playbackProxyUrl(sessionId, body));
      } catch {
        // The /media fallback still loads. Video onError clears the overlay and shows one message.
      }
    }
    void loadPlayback();
    return () => {
      active = false;
    };
  }, [sessionId, t]);

  const captionUrl = useMemo(() => {
    if (!captionsVtt) return null;
    return URL.createObjectURL(new Blob([captionsVtt], { type: "text/vtt" }));
  }, [captionsVtt]);

  useEffect(() => {
    return () => {
      if (captionUrl) URL.revokeObjectURL(captionUrl);
    };
  }, [captionUrl]);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (!mediaReady) return;
    const command = playerCommand(event);
    if (!command) return;
    event.preventDefault();
    const el = mediaRef.current;
    if (!el) return;
    if (command === "toggle") {
      if (el.paused) void el.play();
      else el.pause();
      return;
    }
    if (command === "back") {
      el.currentTime = Math.max(0, el.currentTime - SKIP_S);
      return;
    }
    if (command === "forward") {
      el.currentTime = el.currentTime + SKIP_S;
      return;
    }
    const current = el.currentTime;
    const marker =
      command === "nextMarker" ? nextMarker(markers, current) : previousMarker(markers, current);
    if (marker) seekEvidence(marker.t);
  }

  return (
    <section id="report-player" className="rounded-lg border bg-card p-6" aria-labelledby="player-heading">
      <h2 id="player-heading" className="mb-3 text-xl font-semibold">
        {t("recording")}
      </h2>
      <div
        role="region"
        tabIndex={0}
        onKeyDown={onKeyDown}
        className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-label={t("playerRegion")}
      >
        <div className="relative aspect-video overflow-hidden rounded-md bg-[color:var(--black)]">
          {error ? (
            <div
              role="alert"
              data-testid="player-error"
              className="absolute inset-0 flex items-center justify-center bg-[color:var(--bg-muted)] px-6 text-center"
            >
              <p className="text-sm text-[color:var(--text-secondary)]">{error}</p>
            </div>
          ) : (
            <video
              ref={mediaRef}
              preload="metadata"
              className="absolute inset-0 h-full w-full rounded-md bg-[color:var(--black)]"
              src={src}
              onPlay={() => setPaused(false)}
              onPause={() => setPaused(true)}
              onLoadedMetadata={() => {
                setMediaReady(true);
                setDuration(Number.isFinite(mediaRef.current?.duration) ? mediaRef.current?.duration ?? 0 : 0);
                setError("");
              }}
              onTimeUpdate={() => {
                const time = mediaRef.current?.currentTime ?? 0;
                setCurrentTime(time);
                onTime?.(time);
              }}
              onSeeked={() => {
                const time = mediaRef.current?.currentTime ?? 0;
                setCurrentTime(time);
                onTime?.(time);
              }}
              onError={() => {
                setMediaReady(true);
                setError(t("playbackError"));
              }}
            >
              {captionUrl && (
                <track kind="captions" srcLang={captionLang} src={captionUrl} label={t("transcript")} default />
              )}
            </video>
          )}
          {!mediaReady && !error && (
            <div
              className="absolute inset-0 flex flex-col items-center justify-center bg-[color:var(--bg-muted)] px-6 text-center"
              data-testid="player-empty"
            >
              <p className="text-sm text-[color:var(--text-secondary)]">{t("playerEmpty")}</p>
            </div>
          )}
        </div>
      </div>
      <div className="cs-transport" aria-label={t("transport")}>
        <button
          type="button"
          className="cs-transport-btn"
          aria-label={paused ? t("play") : t("pause")}
          disabled={!mediaReady || Boolean(error)}
          onClick={() => {
            const el = mediaRef.current;
            if (!el) return;
            if (el.paused) void el.play();
            else el.pause();
          }}
        >
          {paused ? <Play className="h-4 w-4" aria-hidden="true" /> : <Pause className="h-4 w-4" aria-hidden="true" />}
        </button>
        <span className="cs-transport-time">{formatTimestamp(currentTime)}</span>
        <input
          type="range"
          className="cs-scrub"
          min={0}
          max={duration || 0}
          step={0.1}
          value={duration ? Math.min(currentTime, duration) : 0}
          aria-label={t("scrub")}
          disabled={!mediaReady || Boolean(error) || duration <= 0}
          onChange={(event) => {
            const next = Number(event.target.value);
            if (mediaRef.current) mediaRef.current.currentTime = next;
            setCurrentTime(next);
            onTime?.(next);
          }}
        />
        <span className="cs-transport-time">{formatTimestamp(duration)}</span>
        <button
          type="button"
          className="cs-transport-btn ghost"
          aria-label={t("skipBack")}
          disabled={!mediaReady || Boolean(error)}
          onClick={() => {
            const el = mediaRef.current;
            if (!el) return;
            el.currentTime = Math.max(0, el.currentTime - SKIP_S);
          }}
        >
          <SkipBack className="h-4 w-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          className="cs-transport-btn ghost"
          aria-label={t("skipForward")}
          disabled={!mediaReady || Boolean(error)}
          onClick={() => {
            const el = mediaRef.current;
            if (!el) return;
            el.currentTime = el.currentTime + SKIP_S;
          }}
        >
          <SkipForward className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <p className="mt-2 text-xs text-muted-foreground">{t("playerHelp")}</p>
      <ReportTimeline
        sessionId={sessionId}
        payload={timeline}
        currentTime={currentTime}
        focusedLaneId={focusedLaneId}
        onFocusLane={setFocusedLaneId}
        onSeek={(time) => applySeek(time)}
      />
      <ul className="mt-4 space-y-2">
        {evidence.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              onClick={() => {
                if (!isSessionWideEvidence(item)) seekEvidence(item.t_start);
              }}
              className="block min-h-11 w-full rounded-md border bg-[color:var(--elevated)] p-3 text-left text-sm hover:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {isSessionWideEvidence(item) ? (
                <span className="font-mono text-xs text-muted-foreground">{t("wholeSession")}</span>
              ) : (
                <span className="font-mono text-xs text-primary">▶ {formatTimestamp(item.t_start)}</span>
              )}{" "}
              {item.quote || item.text}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
