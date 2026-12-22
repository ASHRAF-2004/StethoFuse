# Current StethoFuse architecture

Updated 22 December 2026. This document describes the React/API/worker
system. The original template-based prototype remains historical source; it is
not the current production interface.

## Browser and web service

React 19, TypeScript and React Router provide the public listening studio, account pages
and protected workspaces. Vite produces static assets served by the dedicated
web image on the existing public origin. Route refreshes use the SPA fallback.
The home route is build-time rendered in English/Arabic and both appearances,
then hydrated by the same React tree. Its compiled CSS is included with the HTML;
one external SVG supplies the real sample waveforms across those snapshots. No
identity, account data or token is included. The prepaint bootstrap selects the
saved language/appearance; private/auth routes replace the public snapshot with
a small animated client shell. Other page bundles remain lazy. Chillax supplies Latin typography and IBM Plex
Sans Arabic supplies Arabic. Fonts are self-hosted with their license/source
records. A simple solid split-signal mark is shared by navigation and account
pages; the favicon has an opaque mint tile for dark/light browser chrome.

The former forest and deer scenes are inactive historical source. The approved
snowy pointer-following owl is preserved with the same textures, meshes and
connected-neck renderer, anchored to the listening desk. No flight sequence is
active. Arabic mirrors the owl artwork and pointer yaw together. A lazily loaded
eight-second HLS-CMDS development recording demonstrates track selection with
aligned outputs from PENN, the separator the application uses. Public attribution and
provenance identify the manikin source and demonstration-only status. Public,
account and role pages share white/charcoal/mint
tokens, logical layouts and persistent English/Arabic language controls. Document
language/direction and saved appearance are set before React paint. User-authored
names, notes and resource titles remain raw. Time axes and identifiers stay LTR.
The public HTML includes a branded entrance before the application module graph.
Its CSS sound trace animates independently of React. On a desktop fine pointer,
the public root stays inert until hydration AND the approved owl's first real,
nonblank rendered frame. Download progress is measured bytes; decoding is a
separate stated phase. An explicit still-owl choice appears after 12 seconds;
failed or corrupt downloads offer Retry rather than silently claiming motion
readiness. Touch, Save-Data and reduced motion load only the approved responsive
poster. Private/auth routes use the existing active 24px loader and never fetch
or wait for public owl assets. Ordinary SPA navigation does not replay the entry.

The native field's 142 resources are losslessly packaged into one SHA-256-checked,
fingerprinted request. Original WebP bitstreams, meshes and float arrays are
unchanged. Its public browser/edge cache lasts one year; private data is excluded.
Latin fonts use optional display to avoid a late cold-network layout shift;
cached fonts retain the established typography. Both appearance and entrance
bootstraps are inlined; application modules begin immediately. See
`OWL_ENTRANCE_20261102.md` for the current gate and native transport, and
`LOADING_CACHE_STRATEGY_20261102.md` for the preceding measured public-edge/private-
session cache changes.

## Identity, roles and private access

Firebase SDK handles email/password and Google identity. The existing approved
public web configuration is required both at build time and at runtime. The
shared pure validator pins the existing project and approved auth domains;
a normal production build fails before bundling if configuration is missing or
incorrect. Deployment keeps the existing public settings in the local ignored
frontend `.env.production.local`; its durable public-only copy is under
`OwnerRelease/public-web-config.json`. Neither contains Admin credentials.

Firebase proves identity; FastAPI independently verifies tokens and current
provider/account state. SQLite supplies application roles and explicit resource
grants. Email verification is required for protected workspace access. Healthcare
Staff, Audio Analyst and Administrator share sign-in, but have distinct server-
authorized capabilities. Administrator is not an unrestricted audio-reader role.
There is no production role selector or demonstration authentication fallback.

The Firebase SDK uses browser-session persistence. This is not an HttpOnly or
XSS-proof session. Tokens are not added to media URLs. Same-origin protected
media requests use the API client and render authorized blobs. Authenticated
account changes clear the prior account's visible state. Existing profile names
and all server-issued roles remain authoritative; only an empty initial personal
display name can be initialized from the user's chosen provider profile name.

TanStack Query core belongs to each API-client/auth scope, with memory-only,
bounded metadata entries. Concurrent reads are deduplicated; permission-bearing
metadata revalidates on reuse. Only own preferences have a 30s fresh interval.
Auth/admin/notifications/protected media bypass it. Logout, identity change and
expiry clear/cancel old scopes, and successful mutations invalidate metadata.
Late old-account responses and errors cannot become cached success. Private HTTP
requests remain `no-store`; no private service-worker or persistent offline cache
is introduced. The public homepage alone may use a five-minute edge cache;
account/API/action/version requests explicitly bypass shared caching.

## API and persistence

The public Support form uses a dedicated Cloudflare Worker on the exact
`/api/support*` route; other API paths continue to the existing API. The Worker
validates bounded input and the site Origin, applies rate limits, and sends
branded HTML/plain text through a restricted native email binding to the fixed
verified owner inbox. Visitors supply Reply-To only. Provider acceptance is
awaited before success; errors preserve the visitor's form input. There is no
SMTP password or mail-service API key in the browser or Worker source. See
`services/stethofuse-support/README.md`.

Firebase retains one password-recovery flow. A task-only live provider test
observed verification/reset HTML in the connected owner inbox, consumed the
links, verified sign-in after reset and rejected reuse, then deleted the test
identity without calling the application API. Reusable official CLI admin login
is stored outside source with restricted Windows ACLs. The supported sender name
is branded StethoFuse; full body customization currently fails with provider
`EMAIL_TEMPLATE_UPDATE_NOT_ALLOWED`, including a minimal text-only change.
Prepared HTML is not active. Existing providers, callback URI, users and all
non-template configuration are preserved.

`app/m1/api.py` exposes the current FastAPI routes. SQLite stores accounts,
recordings, jobs, grants, reviews, preferences and safe operational audit state.
Private WAVs and outputs are filesystem resources, served only after per-resource
authorization. Database and private-media paths are explicit, separate from
public source/static files. Private directory permissions fail closed.

The React adapter uses `src/data/live.tsx`, `api.ts` and `liveTypes.ts`. The
`src/frost/` directory is the established live component implementation; its
historical directory name does not select an obsolete production theme.

## Recording and separation

1. Upload a mono/stereo PCM WAV, up to 25 MiB and two minutes, or explicitly start
   browser microphone capture. AudioWorklet captures PCM; the microphone stops
   before preview. Nothing is saved until the user chooses Save.
2. The API validates and stores the original privately with an immutable resource
   identity and metadata. The original is not replaced by processing output.
3. Separate creates a durable queued job. The single production worker owns its
   worker lock, reads only its queue, canonicalizes audio and runs the PENN
   separator on the CPU. The API does not spawn inference inside a request.
4. Heart and lung outputs become independently protected WAV resources, linked
   to their source, job, model version and processing provenance.
5. Users compare tracks, inspect waveforms and share explicitly. Review requires
   an assigned analyst and an explicitly scoped original/result. Role alone
   does not grant another account's audio. Revocation is enforced by the API.

PENN's files are read-only on the server and hash-checked at start; see
[ARCHITECTURE.md](../ARCHITECTURE.md#heart-and-lung-separation). The earlier v2
checkpoint and specification stay unchanged for rollback.
T9 remains consumed held-out evidence and is never used for design or QA audio.
New acceptance generates synthetic PCM in temporary storage. Valid pipeline
output is not evidence of clinical accuracy or a diagnostic claim.

## Deployment and recovery

The existing OwnerRelease wrapper packages the committed frontend and applies
build -> qualify -> preflight -> deploy -> evidence under the real shared lock.
API/worker image pins, Compose/network/data/model guards, prior recovery images
and automatic rollback remain enforced. Normal authorized web releases and any
necessary inspected recovery happen in the current owner conversation. No Axora
terminal or HOST_PLAN approval is required. Other applications and combined
backup/restore remain outside a website release.

## Verification boundaries

Real disposable Firebase registration/sign-in and the verification gate are
checked separately from isolated role/API tests. Staff/analyst/admin screenshots
use fictional test identities and responses from an actual temporary API database;
they do not certify a production privileged-account login. A separate isolated
worker test runs real model inference on generated PCM, verifies finite
4-kHz heart/lung outputs, protects the original and checks production preservation.
Google configuration/authorized origin can be checked without completing consent.
Inbox delivery, clinical suitability and real-device audio quality are not
established by HTTP health, automated accessibility tests or synthetic inference.
