# Product Changelog

## [Unreleased]

### Added

- The public site is sign-in only. Every page is `noindex`. Creating an account needs an invite or an administrator. The privacy notice is at `/privacy`. Sign in with Apple appears only when it is configured.
- Browser RUM is wired with `@splunk/otel-web` 3.2.0 and stays off. The committed token is empty. URL, title, session id, media path, email, and transcript text are redacted before export. Session replay is not loaded. The public privacy notice at `/privacy` describes this. There is no consent banner. See ADR-092 (`092-browser-rum-redaction.md`).
- Speech recognition stays on the worker. An HTTP backend is in the tree and off (`ASR_BACKEND=local`, ADR-091). No host is configured.
- Screen flow and online engagement are scored for webinar, online talk, and recorded video (E3-5). The Screen & flow tab, text-only flow coaching, and the factual-correctness line on existing prompts are in (E3-6 through E3-8). Settings can say when to review a layout (E2-7, OD-3). Stage mode is unchanged. `ONLINE_MODES_ENABLED` stays off. See ADR-090.
- Online sessions measure screen activity, slide changes, segment type, narration alignment, and dead air (E3-1 through E3-4). Stage mode is unchanged. `ONLINE_MODES_ENABLED` stays off. See ADR-089.
- App sign-in is email and password or Sign in with Apple, with admin, member, and viewer roles. Online modes are a per-user flag plus `ONLINE_MODES_ENABLED`. An email allowlist no longer grants access. Cloudflare Access can come off only after the admin account exists. See `deploy/README.md`.
- Phase O2 layout correction: adjust boxes and the analysis window, then re-analyse. The transcript is reused when the window does not change. Online modes stay behind the flag.
- Phase O1 walking skeleton: wizard, prepare_session, read-only layout review, production quality, N/A codes, and the online report header. Online modes stay behind the flag and Cleber's allowlisted account.
- Phase O0 foundations for online and recorded session analysis: scoring 1.1.0, YuNet layout detector, migration 011, synthetic fixtures. `ONLINE_MODES_ENABLED` stays off. Stage scoring is unchanged. OD-1–OD-10 are approved as the spec recommends (22 Oct 2026).

## [0.4.0] - 2026-10-17

### Added

- Content analysis runs inside the upload job. If the language model is down, message and structure categories stay N/A.
- Talk-prep regeneration writes a core message, structure, time budget, cut list, and rehearsal plan from the existing generators.
- Report Objectives tab with planned section times and a personal-baseline badge after three sessions in the same language. The badge does not replace the population score.

### Notes

- Production remains the 0.2.0 private beta until the owner cuts a release and closes the gates in `deploy/README.md`.

## [0.2.0] - 2026-10-10

### Added

- Private-beta web flow for creating sessions, uploading media, tracking analysis, reviewing an evidence-linked partial audio/text report, and deleting all session data.
- Production deployment definition for LION and `stagecoach.cybersphere.com.br`.
- Product, release, security, UAT, and rollback artifacts.

### Security

- Cloudflare Access at the public edge.
- Loopback/private-network service exposure.
- Bounded streaming uploads, generated storage names, ownership checks, and path-containment checks.
- No credentials in source; production values load from Keychain-backed deployment environment.
