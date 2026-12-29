# Changelog

All notable changes to Stage Coach will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- The web UI uses CYBERSPHERE v4 Signal Color (rev. 2026-12-29). Canonical `tokens.css` and `bundle.css` load byte-for-byte. Dark canvas and Light ink are Preto Neural `#1e1e1e`. AI (`--ion`) and horizon tokens use Verde Ascensão `#28d600` in Dark and `#167800` in Light. Status colours and `highlight-signal` stay on the v4 semantic tokens. Logos are the thin-line Voronoi marks. Sign-in sits on `bg` / `bg-app`, the horizon clears the card, cards no longer use a left colour stripe, and the 390px sign-in card keeps equal side margins with no horizontal overflow. This change does not deploy.

### Added

- `ADMIN_EMAILS` (and optional `ADMIN_APPLE_SUBS`) promotes a listed account to admin on a verified Sign in with Apple login, and creates a listed admin that has no account yet. The production and LION compose files now pass the Apple settings, the admin list, and `APPLE_DOMAIN_ASSOCIATION` (served at `/.well-known/apple-developer-domain-association.txt`).
- Trends shows goal progress over time (issue #65). `GET /goals` returns `history`, the goal's value for each finished analysis (one per session, oldest first), and `trail`, for example `fl_filler_sounds_per_min < 3: 4.1 → 3.6 → 2.8 ✓`. The goals panel shows the trail and a small sparkline with a dashed target line. `latest_value` now comes from the newest finished analysis that measured the goal. The report keeps the v3 category-bar goal mark in place of the earlier radar polygon. See ADR-096.
- Linked rehearsals are scored against their talk plan's objectives (issue #62). The prep job writes the `prep_objectives_v1` set from SPEC §9.7. When the report's Objectives tab loads, each objective gets met, partial, not met, or N/A with evidence, the rows are stored in `objective_scores`, and the tab shows the objectives score (partial counts as half), separate from the rubric score. Checks are deterministic word overlap, Needleman–Wunsch alignment, and metric thresholds; no language model is called. Plans made before this change keep their objectives and gain the outline, section-timing, and filler checks. See ADR-095.
- The web UI reads as a stage monitor: canvas, surface, and elevated layers, a high-contrast primary action, and bespoke playback, select, and file controls. Settings are grouped, with advanced options behind a disclosure. Scores, pace, timers, and counts use tabular figures. Transcripts and coaching copy stay within a 75-character measure. Consent purposes use their titles while the text is still loading.
- Public registration is invite-only (ADR-093). An administrator still creates accounts, and can issue a single-use invite. Sign in with Apple links an existing account, and creates a new one only with that invite. The sign-in page shows the Apple button only when the server has the Apple settings.
- Auth pages name the product, use one heading per mode, and keep the verification token on its own step. Shared button, input, select, and field components cover auth, the session list, and the upload actions. Branded not-found, error, and loading pages, per-page titles, a favicon, a share image, and `noindex` on every page. `docs/PRIVACY.md` is published at `/privacy`.
- Practice drills, a weekly plan, rehearsal series, transcript correction, and PPTX deck review. Account usage is capped at 2 GB, one running analysis, and 180 minutes a month unless the quota environment variables say otherwise. `GET /api/v1/account/readiness` lists launch gates and does not open self-serve. Migration `015_practice_loop`. Online delivery scores are unchanged. See ADR-092.
- Browser RUM is wired with `@splunk/otel-web` 3.2.0 and left off (ADR-092, `092-browser-rum-redaction.md`). The committed token is empty. A missing token does not break the page. Before export, the agent strips query strings and fragments and redacts the full URL, document title, session id, media path, email addresses, and transcript text. Session replay is not loaded. Persistence is `localStorage`, with no anonymous user id and no form capture. Do Not Track and Global Privacy Control skip initialization. `applicationName` is `stagecoach`. The public privacy notice is `/privacy` in English and pt-BR. There is no consent banner and no acceptance click. Tony injects the token at image build time only after Cleber says go. This change does not deploy.
- Speech recognition can call an OpenAI-compatible transcription URL when `ASR_BACKEND=http` (ADR-091). The default stays `local` faster-whisper on the worker. Compose passes the URL and token through empty. This change does not set a host, does not change `ASR_MODEL`, and does not deploy. A URL with a username, password, or query is rejected. Redirects are not followed.
- Webinar, online talk, and recorded video reports score `screen_flow` and `online_engagement` from scoring-config 1.1.0 when the evidence gates pass. Stage scores and opportunity ranking stay the same. The Screen & flow tab lists screens, filters them, and seeks the player. Keyframes stay on the signed URL already returned by `GET /sessions/{id}/screens`. `online_flow_v1` writes coaching from text only, drops a factual judgment, and falls back to templates when the model is down. Every prompt file is 1.0.1 and the guard sentence is also on the system prompt. Settings shows Analysis preferences when online modes are on for that user (`review_layout` on `PATCH /me`, stored as `layout_review_pref`). `ONLINE_MODES_ENABLED` stays off. This change does not deploy. See ADR-090.
- Webinar, online talk, and recorded video jobs measure the screen after slides and before content analysis. The step writes `screen_flow.json` and `screen_activity.parquet`, replaces online `slides.json` scenes from those segments. Stage jobs do not run it. `GET /api/v1/sessions/{id}/screens` returns the file, or `404 {"reason":"not_measured"}` when it is absent. Account export includes `screen_flow.json` and `online_flow.json`. Migration `014_screen_flow` stores the document and segments and cascades on delete. Apply it with `alembic upgrade head` before the API writes those tables. This change does not deploy. See ADR-089.

### Fixed

- The LION overlay (`docker-compose.yml` + `infra/compose.lion.yaml`) now exports telemetry. The api, worker, and web get the same `OTEL_*` block as `docker-compose.prod.yml`. `OTEL_EXPORTER_OTLP_ENDPOINT` defaults to `http://host.docker.internal:4318` and can be overridden from the env file. The api runs under `opentelemetry-instrument`, as in prod. Each Celery child now calls `opentelemetry.instrumentation.auto_instrumentation.initialize()` instead of `init_splunk_otel()`, which loads no instrumentors, so tasks produce spans in prod as well. Web gets the `NEXT_PUBLIC_SPLUNK_RUM_TOKEN` build argument, empty by default, so RUM stays off. The base `docker-compose.yml` is unchanged, so local dev and CI still export nothing. This change does not deploy.
- The worker image builds on linux/arm64 again (`make lion-build`). `praat-parselmouth==0.4.5` builds from source there, and its build pulled an unpinned `scikit-build`, whose 1.0.0 release removed `skbuild.platform_specifics`. The build stage now installs pinned tools from `services/analysis/requirements-build.txt` (`scikit-build<0.19`, `setuptools<75`) and then parselmouth with `--no-build-isolation`, before `requirements.txt`. amd64 still uses the prebuilt wheel. Torch pins and the runtime stage are unchanged.
- `npm test` in `apps/web` runs again on Node 24. The script drops `--experimental-default-type=module`, which Node 24 rejects, and runs every `lib/**/*.test.ts` file instead of a hand-kept list. `lib/accessibility.test.ts` was left out of the old list and now runs too: 132 tests in 31 files, up from 130 in 30. The script still needs Node 22.6 or later for `--experimental-strip-types`, and CI uses Node 22.
- Trends clears an old error when a later filter loads, ignores a slow response for an older filter, and shows the translated load error for a non-JSON 502. The context filter lists all 7 session contexts. Goal and trend errors use `role="alert"`, and the goal form sets `aria-busy` while saving.
- PDF export keeps polling with backoff for up to 2 minutes instead of 8 seconds, and reports an error only when the export fails. When it is still queued behind an analysis, the report page says to try again shortly.
- Settings stays mounted when account usage cannot be loaded. Upload quotas treat the in-memory test stand-in as no stored media, and a database error still fails the request instead of allowing the upload.
- An invite is spent by one conditional update (`used_at` still empty and not expired), so two overlapping requests cannot both use it.
- Sign-in uses the Cybersphere lockup, with Stage Coach beside it. The app header uses the compact mark so a 390px page does not scroll sideways. The favicon and share image use that mark.
- Sign in with Apple is also on the invite form when Apple is configured, and it still creates an account only with a valid invite. A baked Apple key set is refused unless `ENV` or `ENVIRONMENT` is explicitly `development`, `test`, or `ci`. `deployment.environment=production` counts as production, including when `ENV` is unset. `docker-compose.prod.yml` sets `ENV=production` on the API.
- The worker boots again on current GitHub runners. `kombu` is pinned to 5.6.2 so Celery can use the Redis 5 client, and `ctranslate2` is 4.6.3 so speech recognition imports on glibc 2.41.
- Webinar uploads through Cloudflare no longer die on the proxy body cap and then claim the file is over 2 GB. An 819 MB recording is sent as 8 MiB chunks, a dropped chunk is retried, and Try again resumes the same upload. "File too large" is shown only when the file is over 2 GiB. A 413 or a dropped connection says the proxy or the connection rejected it. See ADR-085.
- Goal progress comes from the newest finished analysis (`succeeded` or `partial`) in any of the user's sessions. A new upload, or a job that is still running or has failed, no longer turns every goal into `—`.

### Deploy

- LION: redeploy the web and API images. `alembic upgrade head` widens `media_assets.bytes` to bigint (migration 013) before uvicorn. `MAX_UPLOAD_BYTES` now defaults to `2147483648` in `docker-compose.prod.yml`, `.env.example`, and `deploy/stagecoach-run.sh`. A smaller value is ignored, so the old 80 MiB default cannot reject a webinar. No Cloudflare plan change and no new secret. The media volume needs room for the file twice while the chunks are assembled.

- The LION overlay sets `AUTH_URL` from `STAGECOACH_PUBLIC_URL` (default `http://127.0.0.1:8870`) and `AUTH_TRUST_HOST=true`, so Auth.js does not return UntrustedHost on `/api/auth/*`.
- The LION API runs `alembic upgrade head` before uvicorn. A restart at the current head does nothing.
- `deploy/README.md` documents the LION bootstrap command (`sc.sh exec … python -m app.bootstrap_admin`). Online modes stay off per user until an admin turns the flag on at `/admin/users`.

### Security

- Committed files use placeholders for home paths and clearly fake test fixtures. `deploy/com.cyberlabs.stagecoach.plist` is a template (`/Users/YOUR_USERNAME`); substitute the real home directory locally before `launchctl bootstrap`. CI scans the current tree for home paths and credential-looking strings and, since #202, also runs gitleaks over the full git history.
- The dependency audit passes `--ignore-vuln CVE-2026-126360` only while the UTC date is on or before 2026-12-31. `splunk-opentelemetry` 2.13.1 is pinned, and Splunk 2.13.3 still requires `opentelemetry-api` 1.45.1. Remove the ignore when Splunk allows 1.45.2. Tracking: https://github.com/clebervisconti/stagecoach/issues/184
- Browser RUM, when a build-time token is present, removes the full URL, document title, session id, media path, email addresses, and transcript text before export, redacts `/sessions/<id>` and `/prep/<id>` path segments, and drops query strings and fragments. Do Not Track and Global Privacy Control skip initialization. Session replay stays off and is not loaded. The token is not committed.
- Moderate CVE-2026-54285 remains in `@opentelemetry/core` 1.30.1, which `@splunk/otel-web` 3.2.0 bundles. The fix is core 2.8.0. No supported 3.2.x release upgrades onto that core. `npm audit --omit=dev --audit-level=high` fails on high and critical findings and passes with this moderate finding. Do not clear it by downgrading the RUM package.
- API rate limits key the per-user bucket on the verified user id. A token that does not verify is keyed by a hash of the whole token, not the JWT header prefix, which is the same for every HS256 session. `GET /api/v1/me`, the session document, and the session event stream do not spend the user bucket. The per-IP limit remains. Defaults are 8 requests/s per user (burst 120) and 16/s per IP (burst 240). 429 responses include `Retry-After`, and the web proxy forwards it. See ADR-086.
- The CI secret scan also runs gitleaks over the full git history (all refs, full-depth checkout), not only the current tree. The UAT notes use a placeholder for the Cloudflare Access team hostname. Tracking: https://github.com/clebervisconti/stagecoach/issues/202

- App sign-in no longer depends on Cloudflare Access. Email and password sit beside Sign in with Apple. Sessions are httpOnly SameSite=Lax cookies, argon2id hashes, login lockout that does not reveal whether an account exists, Origin checks on BFF mutations, and a session version that dies on password, role, and disable changes. See ADR-083 and ADR-084.
- Roles are `admin`, `member`, and `viewer`. Admin user management is enforced on the API. The first admin is created on the server with `python -m app.bootstrap_admin` and must change the temporary password. No account is committed.
- Online modes and admin access are no longer email allowlists. `PRIVATE_BETA_MODE` does not sign anyone in.
- Password reset email is not sent. An admin sets a temporary password.
- Web production dependency `zod` is `^4.6.7` (resolved 4.6.7), the patched release for GHSA-mrhx-c7xc-m3w5. `eslint-plugin-react-hooks` and `zod-validation-error` resolve to that same copy. The app has no zod call sites. See ADR-080.

### Docs

- Issue and pull request templates, `CONTRIBUTING.md`, and a short README "Contributing" section that points to it. No CI workflow change.
- README documentation links point to files that exist (`docs/SPEC.md`, `docs/DECISIONS.md`, `services/api/README.md`) and the stack says Next.js 16. The e2e `/me` fixture uses `owner@example.invalid`.

### Session page and prepare

- The open session page follows `/events`. It polls the session document every 12 seconds without overlapping refreshes, and it fetches artifacts when the session is ready or partial, or when an event says a step finished or the report should reload. 409 is not ready. 429 backs off using `Retry-After`. "Could not load this session." clears on the next successful refresh.
- Ingest emits a progress event per sub-step (check, poster, audio, analysis video, playback, sprites, modality). The poster is taken from the original before the playback transcode, and the page shows a placeholder until that image exists. Playback uses libx264 `veryfast` at CRF 23. Transcode timeouts scale with duration (floor 180 seconds, cap 7200). The worker stores `media_assets.duration_s` after ffprobe. The elapsed clock treats a timezone-less timestamp as UTC.
- The layout-review headline follows the per-segment timeline: the dominant layout by duration, and how many segments include the camera. A single composition keeps the previous sentence. The detector is unchanged.

### Long-session content analysis

- `content_llm` maps `outline_v1`, `message_v1`, `story_impact_v1`, and `audience_clarity_v1` over transcript chunks of at most 6k tokens, then reduces each prompt to the stage schema. `open_close_v1` stays the first 60 seconds and the last 90 seconds.
- Talks longer than 12 minutes, or with more than 6k estimated transcript tokens, use one sample (k=1) for map and reduce. Shorter talks keep k=3. Quote, segment-id, and emotion-term checks still run. `content.json` records `k` and `chunk_count`.
- The stage stops at a wall-clock budget (default 8 minutes, `CONTENT_LLM_BUDGET_S`) after the current model call. Finished prompts are kept. Unfinished prompts stay N/A. The analysis job continues, and the timeline says which prompts finished.
- The processing timeline still has one Content step. Its message shows chunk progress (`outline 1/2`). The first finished prompt refreshes the report.
- Long talks chunk the outline at 2,500 tokens. Local model calls stream, so the read timeout is the gap between bytes. `CONTENT_LLM_TIMEOUT_S` (default 180, cap 600) and `CONTENT_LLM_BUDGET_S` (default 8 minutes, cap 30) scale with the transcript. A timed-out chunk is retried once. One timeout drops that chunk and leaves the other prompts running. See ADR-087.
- A finished job is `partial` when the report is partial, coverage is under 60%, or the content step did not finish. The session status follows. No migration.

### Report measurements

- Integrated loudness is the ebur128 summary. −70 LUFS is the silence floor and is not scored. A silent default audio stream is not used when another stream has speech. The loudness-normalised analysis WAV is not the production measurement. See ADR-088.
- The report shows metric names and units. Session-wide evidence says "Whole session" instead of 00:00. Strengths use category names, and a top opportunity is not also listed as a strength.
- Categories the language model did not finish say so, including reports already stored. Online sessions can open the layout and re-analyse. There is no content-only retry.
- Online gaze is scored on camera-full time. Coverage under 20% is N/A. Coverage under 50% caps confidence. Stage gaze is unchanged.
- A partial report's headline says "Partial score" instead of a level name such as "Strong".

### O2 editable layout review

- Adjust camera, screen, other, and ignore boxes on `/sessions/[id]/layout`. Save with `PUT /layout` and analyse again without a new upload. `?edit=1` deep-links. The report menu opens the same editor and reuses the transcript when the analysis window is unchanged.
- Analysis window trim (minimum 60 seconds), segment split/merge, and stable multi-segment detection. Region crops still use the longest span.
- O1 polish absorbed here: playback errors render inside the video box, consent-off copy says "Layout check", wizard steps 1–2 navigate, the camera chip sits 4 px inside the box, and online report actions move into the menu at narrow widths.

### O1 real-stack round 3 (LION)

- English `WAV2VEC2_ASR_BASE_960H` (~360 MiB) is SHA-256 baked under `TORCH_HOME/hub/checkpoints`. Portuguese alignment uses whisperX's default `jonatasgrosman/wav2vec2-large-xlsr-53-portuguese` snapshot under `/models/alignment` (~1.18 GiB). Offline smoke loads both models with networking off and runs `whisperx.align`.
- Camera-crop `face_visible_ratio` is measured at native crop width. Stretching a ~320 px 1080p PiP tile to 960 px pushed the synthetic face outside YuNet's 10–300 px band (ratio 0.0). YuNet now upscales only sub-320 crops so the short side is 320, and letterbox-pads the rest. Tests assert ratio > 0.5 on `composite_pip_tr` and ~0 on a faceless crop.
- The OpenCV 5.0.0 `setPreferableTarget Targets are not supported` warning is the YuNet FaceDetectorYN net (only `cv2.dnn` net in-tree). CPU backend/target stay pinned; the C++ logger is quieted around `create` / `setInputSize`.
- Measurement: `content_llm` was 244 s on a 2-minute clip (15 whole-transcript local-Qwen calls, no chunking). A 60-minute webinar is ~30× the tokens; expect ~95–120 minutes if the 180 s per-call local timeout does not fire, or a failed/N/A content stage if it does. No job-level wall-clock budget. See ADR-078 addendum.

### O1 real-stack round 2 (LION)

- WhisperX runtime deps (`nltk`, `pandas`) are pinned in `requirements-alignment.txt`. NLTK `punkt_tab` / `punkt` are baked into `/models/nltk_data`. A worker test imports whisperx and aligns a short speech clip.
- Online fixtures mux license-clean espeak-ng speech (committed WAV, not a person's voice). Tests assert ASR words > 0 and alignment succeeded.
- MediaPipe pose / hand / face `.task` files and `Systran/faster-whisper-small` are SHA-256 baked into `/models` (about +0.5 GiB). Runtime download remains the fallback. CI runs `offline_runtime_smoke.py` with `--network=none`.
- `face_visible_ratio` is measured with YuNet on the camera crop and mapped as the first real number (0.0 is kept). Fusion no longer turns 0.0 into `null`.
- YuNet sets the OpenCV DNN backend/target to CPU so start-up does not warn `setPreferableTarget Targets are not supported`.
- `make lion-*` accepts `COMPOSE_PROJECT_NAME`, `ENV_FILE`, and `LION_OVERRIDE`. `lion-up` does not start `worker-beat`.
- `.gitleaks.toml` allowlists only the public faster-whisper companion-file SHA-256 digest (gitleaks 8.24 `[allowlist].regexes`, not the whole prefetch script).
- Web production pin is `next@16.4.1` (GHSA-2464-fhr4-w9xw and the other 16.4.0 advisories).

### LION arm64 worker and O1 real-stack

- Worker image builds on linux/arm64 from this tree: torch/torchaudio **2.4.1+cpu** (amd64, PyTorch CPU index) and **2.4.1** (arm64, PyPI). Alignment cannot float torch. `g++` / `make` / Ninja stay in the build stage with `CMAKE_POLICY_VERSION_MINIMUM=3.5` so parselmouth compiles; the runtime image does not keep compilers.
- CI builds the worker for `linux/arm64` on GitHub's native `ubuntu-24.04-arm` runner (no QEMU; buildx `type=gha` cache). The job is skipped on PRs that do not touch the worker, packages, Dockerfiles, or requirements. It always runs on `main`. Import smoke: `torch`, `torchaudio`, `parselmouth`, `mediapipe`, `cv2`.
- Silero VAD is prefetched into `/models/silero-vad` (v6.2.3, hash-checked) and loaded with `trust_repo=True`, so torch.hub no longer prompts and dies with `EOF when reading a line`.
- YuNet is baked into `/models` at build time (SHA-256 from ADR-062). Runtime download remains a fallback. Production Compose no longer mounts a volume over `/models`.
- `composite_pip_tr` now has a generated CC0 synthetic face in the camera tile. YuNet classifies `composite` with camera and screen IoU ≥ 0.85.
- `generate_online_fixtures.py` accepts `--duration` and `--resolution` for 120 s and 60 min timing clips.
- LION overlay uses `!reset` / `!override` so only loopback 8870 / 6380 / 9010 are published. MinIO is Chainguard (quay.io returns 401). Lab web runs `node server.js`, not `npm run dev`.

### Online and recorded sessions (Phase O1)

- Full-page wizard at `/sessions/new` (four mode cards, one file, deck before media). Stage path stays the inline form when the flag is off.
- `tasks.prepare_session` runs ingest + single-layout detection. Layout review is read-only. Crops come from the original file.
- `na_code` enum sits next to `na_reason`. Production quality is scored from cheap signals. New online categories are N/A except that one.
- Report shows a mode badge, core delivery, and a NOT MEASURED section. BODY is hidden for online modes.
- Upload limits are 2 GB and 120 minutes. Online modes require the flag and an allowlisted email (OD-10).
- Processing timeline and PARTIAL badge follow CYBERSPHERE v2 (icon + word, no colour-only status).
- Design-review rework: mode cards reflow at 390, selected fill/border, Q&A switch, file-too-large alert, preparing-only S2, HTML layout boxes, timeline order, and a true S5 success fixture.
- Design-review v2: restore the Stage player and processing report, drop fixture values from production, distinguish auto vs user layout confirmation, read-only auto layout, consent-off skips, and pt-BR layout copy.
- Design-review v3: confine the empty-player overlay to the video, send an explicit `consent_video_off` problem from the API, and keep vision-unavailable distinct from consent-off. Same-pass: em-dash fallbacks, ICU plurals, Localizando/Verificando, Pulada / audio-only badge, 390 chip nowrap, exact Tab order.

### Blank delivery categories on a scored talk

- A failed quote check on the claims list no longer zeroes audience fit and clarity when those levels agreed across samples.
- Vocal variety and energy stay N/A, with a reason, when every measured signal is below the 0.40 confidence floor. They no longer appear as an empty score.
- The `noisy_low_snr` golden now expects pace, vocal variety, and fluency to be N/A for the same reason (confidence 0.3 < 0.40), not applicable-with-a-blank-score.

### Online and recorded sessions (Phase O0)

- Scoring config 1.1.0 adds delivery modes and four new categories. Stage weights stay identical to 1.0.0. A missing context curve is N/A instead of a crash.
- YuNet (MIT) is registered with a SHA pin for layout face boxes. The detector is injectable; tests use `FakeFaceDetector`.
- Migration `011_online_sessions` adds mode columns and `session_layouts`. `SessionCreate` online fields stay behind `ONLINE_MODES_ENABLED=false`.
- Successful analysis jobs end `succeeded` / session `ready`. `overall.partial` remains a coverage flag.
- Person presence uses a skin-and-motion heuristic instead of a constant 0.8.
- Synthetic fixture generator and `scripts/bench_online_cpu.py` are in tree. Generated videos are not committed.
- Owner decisions OD-1–OD-10 are approved as the spec recommends (22 Oct 2026). The flag stays off.

### Online and recorded sessions (spec only)

- `docs/online-sessions/SPEC.md` is the draft for delivery modes, layout review, and four new categories. Phase O0 implements the foundations. `ONLINE_MODES_ENABLED` stays off.

### Pose tracking on the LION worker

- MediaPipe 1.1.1 is the arm64 build. The worker image installs `libegl1` and `libgles2`, which that build loads when it opens the pose landmarker.

### Content scores when the local model returns an empty JSON schema body

- A strict JSON-schema request that comes back with an empty answer is retried as a plain completion.
- The local Qwen request uses LM Studio's native chat API with reasoning off. The OpenAI-compatible endpoint ignores that switch and spends the token budget thinking.

### Word alignment on the live job

- `tasks.run_mvp_analysis` aligns the transcript after speech recognition when WhisperX is installed.
- A missing package records the step as skipped and the rest of the report still finishes.

### Cybersphere visual system

- The app uses the Cybersphere tokens, D-DIN and Geist, a side navigation, and a light/dark control that remembers the choice.
- Status color is limited to success, warning, critical, and info. Panels use a hairline and a 4px corner.

### Analysis status on the session

- The report page lists every pipeline step, names the one that is running, and shows a short reason when a step fails.
- A stage is stored as running when it starts, so a refresh still shows where the job is.
- The upload button reports percent complete, and the session list uses status labels, the overall score, and a next action.
- The report reads score, then what to practice, then the recording.
- Vision skips with `mediapipe_unavailable` when the package is not installed, instead of failing the stage.

### Wired the live jobs to the coaches that were already tested

- `tasks.run_mvp_analysis` calls content analysis before final scoring and passes the session's Q&A flag. A down model writes `content.json` with `unavailable` and those categories stay N/A.
- `tasks.prep_llm` builds a real plan from the prep generators. The local model is optional for the core-message candidates; a failure keeps the deterministic ≤15-word claim.
- `GET /sessions/{id}/coaching` feeds the report Objectives tab. `users.personal_baselines` stores median/MAD after three same-language sessions.

### Phase 3: Talk-prep coach + objectives + trends (In Progress)

##### Changed - Default LLM is local LM Studio / Qwen (owner decision 2026-10-16)
- Default provider is `local`; model `qwen/qwen3.8-27b`; base URL from `LOCAL_LLM_BASE_URL`
- No API key for the default. `XAI_API_KEY` is optional; the app boots without it
- xAI/Grok stays selectable in Settings and warns that data leaves the machine
- `infra/compose.lion.yaml` publishes only `127.0.0.1:8870` plus Redis `6380` and MinIO `9010`

##### Added - Zip data export and 7-day account deletion (issue #67)
- `POST /me/export` zip: sessions, scores, evidence, transcripts, plans, consents + 24 h signed media links
- `DELETE /me` starts a 7-day grace; `POST /admin/account-deletions/finalize` hard-deletes when due
- Confirmation email + content-free audit; Settings download / delete / cancel
- Tests use HMAC stand-ins (no live S3 or Resend)

##### Added - Resend transactional email (issue #67 / D10)
- Resend adapter behind `send_email`; console stand-in when `RESEND_API_KEY` is unset
- text + HTML templates for verification and password reset; retry/backoff
- Logs never include bodies or tokens; Cyberlabs DNS steps in `docs/email.md`

##### Added - Plan editor, readiness scores, Markdown/PDF export (issue #61)
- `/prep/{id}` inline edit + regenerate with feedback for every prep section
- Readiness for categories 1–8 and 16–17 from materials; 9–15 N/A until rehearsal
- Top 3 changes; Markdown download and print/PDF page

##### Added - Trends API + dashboard (issue #64)
- `GET /trends` filtered by metric / category / context / language
- Incompatible sessions (other context or scoring-config major) marked not comparable with a reason
- Sparklines, most improved, and needs attention on `/trends`

##### Added - Plan-a-talk form + prep_clarify_v1 (issue #56)
- `/prep` form fields per SPEC §9.1 (en / pt-BR); description capped at 4,000 characters
- `POST /plans/{id}/clarify` runs `prep_clarify_v1` (≤ 5 questions); skip writes explicit assumptions
- Stand-in extractor in tests; live LLM is an optional `generate` hook only

##### Added - talk_plans, goals, objective_scores + plan API (issue #55)
- Reversible Alembic `008_talk_plans`
- `POST/GET/PATCH /plans` and `POST /plans/{id}/regenerate` enqueue `prep_llm`
- User edits and regenerations increment `version`; history stores field names / feedback length only
- Ownership 404; `prep_*` LLM bodies deferred to #56–#62

### Phase 2: Video, slides, full report, PDF (In Progress)

##### Added - Phase 2 exit fixtures and CPU bench (issue #54)
- Stage / to-camera / screen-recording fixtures assert the N/A matrix and non-zero confidence
- CPU fusion-only ratio ≤ 1.5× on the synthetic transcript; vision scripted-frame s/media-minute recorded in ADR-042
- GPU and full-pipeline 20-min P50 are flagged (this CI is CPU-only)

##### Added - Report accessibility WCAG 2.2 AA (issue #53)
- `@axe-core/playwright` on the report (test-only; axe-core is MPL-2.0 and was already a transitive dep)
- Keyboard-only coverage of player, evidence chips, and timeline lanes
- Captions from the transcript (`<track kind="captions">`)
- Color-blind hatch patterns on radar and timeline; `prefers-reduced-motion`

##### Added - Observability: OTel, Prometheus, admin cost (issue #52)
- API and workers start OTel when `OTEL_EXPORTER_OTLP_ENDPOINT` is set (existing Splunk distro)
- Prometheus `GET /metrics` with handler templates only (no PII labels)
- Admin `GET /admin/analysis-costs` gated by `STAGECOACH_ADMIN_EMAILS`
- Error tracking stays `none` until the owner chooses Sentry SaaS, self-hosted, or none — no Sentry SDK

##### Added - In-app References, Myths and limits, scoring config (issue #51)
- `GET /research/sources` lists [S1]–[S56] from `docs/research/sources.md` with stable anchors
- `/research` References page; category cards and metric info link to `#S#`
- `/research/myths` renders SPEC §4.8 (no 7-38-55, no emotion reading, no accent scoring)
- Read-only `/config/scoring/{version}` and `GET /config/scoring/{version}`

##### Added - AI provider settings (owner decision 2026-10-14)
- xAI (Grok) remains the default
- Settings → AI providers: local OpenAI-compatible (LM Studio / Gemma), Anthropic, OpenAI, Gemini, custom URL
- Non-default cloud providers warn that analysis text leaves the machine
- API keys from env / secrets only; never stored in settings or the repo
- Tests use in-memory stand-ins (no live calls)

##### Added - Retention sweeper, lifecycle backstop, envelope encryption (issue #50)
- User retention choices: delete after analysis, 30 days (default), or keep until session delete
- Nightly Celery beat `retention_sweeper` deletes `media_assets` past `retention_until` (time-travel test)
- `audio16k` and the analysis proxy are removed when the job completes
- Derived biometric JSON (`expression_metrics.json`) is SCENC2 envelope AES-GCM; local KEK in dev, KMS left as an owner decision
- Object-storage lifecycle rules live in `infra/object-storage-lifecycle.json` (not applied in CI; minio profile skipped)

##### Added - PDF export via Playwright Chromium (issue #49)
- `POST /sessions/{id}/export/pdf` enqueues a CPU worker job; `GET /exports/{id}` and `/file`
- Print HTML sections follow SPEC §8.9; charts are SVG; keyframes replace video
- Transcript is omitted unless "include transcript" is ticked
- Visual snapshot compares the print view to the web report score and layout

##### Added - Body tab and Slides tab (issue #48)
- Body: gesture heat strip, wrist-space silhouette, events list, sway, yaw histogram, notes-down, opt-in expressivity, data-quality panel
- Slides: filmstrip with dwell, words, title type, Glance level, reading %, facing-screen seconds; click seeks
- Suggested assertion titles appear only from `slides_v1`, labeled AI
- Missing vision or slides stay N/A; no invented scores

##### Added - Video-synced timeline lanes (issue #47)
- Lanes: sections, slides, fillers, long pauses, rushing, monotone, gestures, audience-facing, smiles (opt-in), CLT/story, Q&A
- Toggleable lanes, sprite hover (ingest 5 s / 160px), click-to-seek, two-way playhead
- J/L jump markers in the focused lane; Space and ←/→ stay on the player

##### Added - Partial results and graceful vision degradation (issue #46)
- SSE `partial_ready` events list scored category ids; `done` marks the terminal report
- Audio/text fusion runs before vision so the report page can render live cards while processing
- Vision failure continues the job: categories 12–14 stay N/A with “Vision stage failed…”, never invented scores
- Consent-off and accessibility reasons still take precedence over a failed-vision reason

##### Added - Category 15 energy & presence fusion (issue #45)
- Composite E(t) = mean of z-scores of loudness, PVQ, gesture activity, and expressivity when each exists
- Trajectory is last-third minus first-third; missing modalities stay N/A, never a made-up score
- Not labeled as confidence detection; no SER models
- `ep_confident_language` / `ep_recovery` use LLM levels when present; recovery is N/A without disruptions

##### Added - Category 8 visual aids and slides_v1 Glance Test (issue #44)
- All `va_*` scoring.yaml metrics, including reading-ratio 3-gram overlap
- `slides_v1` on at most 20 slides via the existing LLM client; missing key → glance N/A, never a fake level
- N/A when no slides and no deck; deck-only alignment multiplies reading-ratio confidence by 0.6
- Golden test on a synthetic screen-recording fixture

##### Added - Slides stage: PySceneDetect, keyframes, deck, OCR (issue #43)
- Slide region: full frame for screen recordings; stage uses a bright low-motion quadrilateral (H)
- Scene changes via PySceneDetect ContentDetector (BSD-3-Clause); merge gaps under 2 s; ffmpeg scene fallback
- Keyframe is the sharpest frame (Laplacian variance) in the first half of each segment
- python-pptx / pdftotext for uploaded decks; Tesseract `eng`/`por` otherwise (PaddleOCR not used)
- Video slides matched to deck pages with TF-IDF cosine or average-hash when OCR is sparse
- Sandbox antivirus: magic bytes, zip-bomb/macro/JS checks; ClamAV if `clamscan` is on PATH
- `POST /sessions/{id}/deck` stores PPTX/PDF beside the session; audio-only with no deck stays empty

##### Added - Category 13 audience-facing / gaze proxies (issue #41)
- All `ec_*` scoring.yaml metrics from head yaw/pitch and MediaPipe `eyeLook*` blendshapes
- To-camera vs stage thresholds (H); wide shots cap confidence at 0.6 and disable eye-gaze
- UI wording is "audience-facing time (head orientation)", not eye contact; L2CS-Net is not used
- Audio-only, screen recordings, missing faces, and accessibility opt-out stay N/A

##### Added - Category 12 gestures & body + accessibility profile (issue #40)
- All `gb_*` scoring.yaml metrics from pose trajectories and vision events (`gb_gesture_speech_sync` weight 0)
- Hands-visible < 40% → hand-based metrics N/A; webcam framing caps confidence at 0.6; audio-only is N/A
- Accessibility profile (seated/wheelchair, limited mobility, one-handed, prefers_no_video_metrics) disables or adjusts metrics; never inferred
- Unit tests on synthetic trajectories; fusion scores only when `gesture_metrics.json` exists

##### Added - Category 14 facial expressiveness signals, opt-in (issue #42, D8)
- `facial_affect` is scored only when `expression_analysis` is granted (off by default)
- Metrics from MediaPipe blendshapes: smile presence, expressivity index, expression variety
- Incongruence flags are low-confidence observations from content cues overlapping smile/flat-face events
- Forbidden-terms tests cover UI, consent policy, and generated report/expression JSON (en and pt-BR)
- No SER models; no emotion labels

##### Added - Vision events, quality JSON, camera-setup check (issue #39)
- Timestamped `vision_events.json`: gesture strokes, self-adaptors, crossed arms, notes-down, screen turns, locomotion; smile and flat-face only with `expression_analysis`
- `vision_quality.json`: visibility ratios, pixel sizes, luma, camera motion, occlusion, declared vs detected camera setup
- Setup mismatch writes a warning and scales event thresholds; worker receives `camera_setup` from the session
- No emotion labels; synthetic fixtures only

##### Added - Vision stage: MediaPipe pose/hands/face (issue #38)
- CPU-only MediaPipe Tasks VIDEO mode: pose every 15 fps frame, face and hands at 10 fps
- Primary-person IoU tracking, One-Euro then Savitzky-Golay smoothing
- Encrypted `pose.parquet` / `face.parquet` per-second aggregates; raw landmarks discarded unless `keep_detailed_tracking`
- Model SHAs and Apache-2.0 evidence in `models/model_registry.json` and `model_registry` table
- OpenFace is not a dependency; no emotion labels in artifacts

##### Added - Consent UI and `/me/consents` (issue #37)
- `GET /me/consents` and `POST /me/consents` with append-only rows, policy SHA-256, and revocation
- Separate toggles for `video_analysis`, `expression_analysis` (off by default), and `keep_detailed_tracking` in en and pt-BR
- Pipeline gate: no vision processing without `video_analysis`; no facial metrics without `expression_analysis`; raw landmarks only with `keep_detailed_tracking`
- Session upload snapshots current consents into `consents.json` for the job

## [0.2.0] - 2026-10-10

### Added
- Private-beta upload → background analysis → partial report → delete flow
- Production Compose stack on LION (`127.0.0.1:3107`) behind Cloudflare Access
- Health endpoint `GET /api/health` for the web BFF

### Phase 1: Audio + text MVP report (In Progress)

##### Added - Phase 1 exit e2e, CPU bench, and filler disambiguation (issue #36)
- Playwright e2e covers upload → progress → report → delete (en) and the same path in pt-BR
- Transcript tab shows né/tipo/então (and like/so) heuristic readings; only confirmed fillers count toward `fl_filler_words_per_min`
- `scripts/bench_phase1_cpu.py` times ingest → ASR → audio-features → fusion → report on a 10-minute synthetic clip
- Observed wall times are recorded in `docs/demos/phase-1.md` (unmeasured claims are labelled as such)

##### Added - Golden fixtures and metric validation start (issue #35)
- Three synthetic licensed clips (`en_clean`, `ptbr_clean`, `noisy_low_snr`); no personal recordings
- `scripts/process_local.py --golden` compares fusion output with ±2 score points and ±5% metrics
- Noisy fixture (SNR 10 dB, confidence 0.3) is Low and excluded from overall
- `docs/VALIDATION.md` logs fillers, WPM, and pauses on ≥ 20 min annotated timestamps per language (en, pt-BR)

##### Added - Fusion scoring and report (issue #30)
- `fusion_scoring` stage maps existing `metrics.json` / `content.json` / transcript / audio features onto scoring-config v1.0.0
- Missing inputs mark a category N/A; video categories 8 and 12–14 are N/A with reasons
- `report` stage writes facts-only coach text, attaches drills via `drill_rules.yaml`, and writes `report.json`
- Reversible Alembic migration `003_result_tables` for transcripts, metric_values, category_scores, overall_scores, evidence_items, insights
- Provenance records scoring-config 1.0.0 and model versions
- Smoke fixture now produces `analysis_result.json` and `report.json`

##### Added - Player, transcript highlights, Voice tab (issue #33)
- Evidence chips seek to `t_start − 2 s` (clamped at 0)
- Keyboard player: Space, ←/→ 5 s, J/L evidence markers
- Transcript tab: speaker labels, click-to-seek, highlight toggles, filler breakdown, TXT/SRT/VTT export
- Voice tab: pace with context band, pitch, loudness/energy, pause histogram, filler-per-section with 5/min and 12/min lines
- Unavailable series stay unavailable (not plotted as zero)

##### Added - Report v1 UI (issue #32)
- Session report page reads `GET /sessions/{id}/report` (analysis_result view model)
- Summary card: overall as `71 ± 4 · Strong`, Partial badge, coverage, config-weight tooltip
- SVG radar of 6 pillars with N/A gaps (never plotted as 0) and a table alternative
- Key metrics strip with info dialogs (definition, source/heuristic, confidence)
- Top-3 opportunities, strengths, weaknesses, and category cards (score, level, confidence chip, why-this-score, counterfactual, source keys, N/A reason)
- en and pt-BR strings; no emotion-inference terms
- Node tests for the view model plus a forbidden-terms scan of UI strings

##### Added - Report API (issue #31)
- `GET /sessions/{id}/report`, `/analysis`, `/transcript`, `/series/{name}`, `/media`, `/media/playback`
- `POST /evidence/{id}/dispute` stores a note and sets `user_disputed`
- Ownership checks: a user can read only their own sessions
- Playback URL is HMAC-signed and expires in 15 minutes
- Redis token-bucket rate limits on `/api/v1` (per user and per IP)
- Smoke: `GET /report` returns the synthetic fixture `report.json`

##### Added - Session hard delete + audit (issue #34)
- `DELETE /sessions/{id}` removes `MEDIA_ROOT/{session_id}` files, the object-store prefix when MinIO is reachable, and CASCADE DB rows (session, assets, jobs, steps, scores, evidence, insights, transcripts)
- Writes `audit_log` `session.delete` with object count and row counts only (no title, transcript, quote, or storage URIs)
- Writes `deletion_requests` proof with remaining counts; HTTP 500 if anything is left
- Search index is not deployed in Phase 1, so there are no index entries to remove
- Unit tests cover leftover files, prefix isolation, and content-key rejection; smoke plants files under the session dir (never `smoke-fixture`) and asserts 204 then 404

##### Added - Audio-features stage
- `audio_features` stage (issue #24, SPEC §6.4) writing `prosody.parquet` (10 ms), `pauses.json`, `syllables.json`, `audio_metrics.json`
- Two-pass Praat F0 with speaker-adaptive floor/ceiling and octave-jump removal
- PVQ and semitone-relative pitch (Hincks [S24]); de Jong & Wempe syllable nuclei [S25]
- Pause classification (boundary vs mid-sentence) from ASR punctuation
- SNR estimate and heuristic music/noise flags that feed confidence
- ADR-013: parselmouth GPL is server-side only
- Unit tests: sine / chirp → F0 and PVQ; pause, SNR, and artifact checks

### Phase 0: Foundations (In Progress)

#### [0.1.0] - 2026-10-09

##### Added - Scoring Configuration and Engine
- Complete scoring configuration v1.0.0 per SPEC §4
  - 17 categories across 6 pillars
  - 60+ sub-metrics with research-grounded curves
  - 6 context weight profiles (keynote, breakout, exec briefing, sales, virtual, class)
  - All metrics labeled as research-based (with source keys) or heuristic
- Python scoring engine (`packages/scoring/`)
  - Piecewise-linear curve interpolation
  - LLM level → score mapping
  - Confidence-based inclusion factors
  - Category and overall score aggregation
  - N/A handling and gates
  - Opportunity ranking by impact
- Comprehensive unit tests (curves, engine, config validation, schema validation)
- Research sources bibliography (docs/research/sources.md) with 56 verified references

**Owner Review & Approval**: Product owner reviewed and approved the scoring configuration and scoring engine on **2026-10-08** per §12.1 step 8. This unblocks Phase 1 pipeline development.

##### Added - Database and Type Generation
- Alembic database migration framework
- Baseline migration (001) with Phase 0 schema per §7.3:
  - `users` - user accounts with accessibility preferences
  - `consents` - append-only consent tracking
  - `sessions` - recording sessions with context
  - `media_assets` - media files with retention policies
  - `analysis_jobs` - pipeline job tracking
  - `job_steps` - stage execution records
  - `scoring_configs` - immutable versioned configs
  - PostgreSQL extensions: pgcrypto, citext, uuid-ossp
- SQLAlchemy 2.0 models for all tables
- Type generation from JSON schemas to pydantic v2 models
- CI check for stale generated code

##### Added - Infrastructure
- Monorepo structure per §7.2
- Docker Compose with Postgres 16, Redis 7, MinIO, Mailpit
- Makefile with dev, test, lint, migrate, generate-types commands
- GitHub Actions CI: lint, type check, tests, config validation, secret scan, compose smoke test
- Architecture Decision Records (ADR-001 through ADR-006)

##### Added - Next.js Web Application
- Next.js 14 with App Router and TypeScript strict mode
- Tailwind CSS with shadcn/ui theming
- next-intl for bilingual support (en, pt-BR)
- Auth.js v5 with Nodemailer SMTP provider
- Marketing landing page + app shell (sessions/trends/prep/settings pages)
- Strict Content Security Policy per §10.7

##### Added - FastAPI Backend
- FastAPI with pydantic v2
- JWT verification for Auth.js tokens (HS256)
- GET/PATCH `/api/v1/me` endpoints
- POST `/api/v1/sessions` endpoint (returns session + tus_url)
- RFC 9457 problem+json error responses

##### Added - Full Dev Stack
- Celery worker skeleton with cpu/gpu/llm queue declarations
- TUS server for resumable uploads (tusd)
- Database seed scripts (demo user, scoring config)
- Updated `make dev` workflow

##### Added - Privacy Baseline
- docs/PRIVACY.md stub per §10
- Gitleaks secret scanning in CI
- Structured logging (no PII/media)

## Version History

- **0.1.0** - Phase 0 Foundations (Complete)
  - Issues #1-#16: Monorepo, scoring engine, database, type generation, web app, auth, dev stack
  
---

## References

- SPEC: docs/SPEC.md
- ADRs: docs/DECISIONS.md
- Acceptance Criteria: §12 of SPEC.md
