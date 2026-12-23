# Changelog

Changes use dates and immutable source/release identities, not invented semantic versions. Historical experiments remain in `docs/`.

## 2026-12-23

- The public listening sample is now a real recording of an adult patient (BRACETS dataset, CC BY 4.0). It replaces a recording from a training manikin. Live since 23 December 2026 as website `20261223T013802Z-63b34df60751` from branch `release/sample-20261223` (`a61e263`); the server did not change. See [ATTRIBUTION.md](frontend/public/audio/listening-sample/ATTRIBUTION.md).
- Released live from branch `release/guest-20261222` (`e4219dc`): guest access, the quarter lung mix and the calm start. Server `20261222T215950Z-a48c5df6a57e`, website `20261222T220141Z-eceb15b5c32a` (times in UTC). Database schema 3 and stored data are unchanged.
- A complete guest visit on the live website passed, and its data was deleted at sign-out. A visitor who signed out during a separation lost access at once; the data was deleted about two minutes later.

## 2026-12-22

- Heart and lung separation now uses PENN (Wang et al., 2026), with credit to its authors. The heart track keeps sound below 250 Hz. The lung track mixes PENN's lung output with the filtered recording, 60-1200 Hz.
- Results from the earlier model stay available. The owner can choose **Separate again** to use PENN on an old recording.
- Insights count a recording as ready when any separation model finished it.
- The public listening sample, website questions, README and architecture describe PENN.
- Released live as `20261222T012115Z-d933d9e6c48b` from branch `release/penn-20261222` (`b6a9b4f`): the previous live version plus PENN. Database schema 3 and stored data are unchanged.
- New murmur model, trained for this project. In a one-time test it found 45 of 50 murmurs with 18 false alarms in 200 patients; the earlier model found 0 of 60. The app no longer says "No clear murmur". With another stethoscope most murmurs are still missed. Released live as `20261222T083517Z-a857b863f1a8` from branch `release/penn-20261222` (`a25cfb4`). See [MURMUR_FINDING.md](docs/MURMUR_FINDING.md).
- Guest access: a visitor can try the real application without an account, as healthcare staff and as audio analyst. Everything is deleted at sign-out or after three hours. See [GUEST_ACCESS.md](docs/GUEST_ACCESS.md).
- Less heartbeat in the lung sound, and loud starts are turned down. The lung mix is now one quarter filtered recording instead of one half. See [SOUND_CLEANUP.md](docs/SOUND_CLEANUP.md).
- Case details and the patient board are in `main` but **not live**. They need database schema 4 and their own reviewed release.

## 2026-11-05

- Selected Resend Free after the owner declined all payments. Added a restricted HTTPS transport, quota/auth failure handling, idempotency and an owner-only preview gate; no paid fallback or automatic upgrade path.
- Activated the exact preview-proven free sender after real English/Arabic inbox and one-use action tests. Public browser selection, SPF/DKIM/DMARC, new-password sign-in and test cleanup passed; temporary preview access was removed.

- Published the verified application and documentation to the default `main` branch; preserved the existing branch/history.
- Added a restricted custom account-mail service and safe frontend capability adapter, with English/Arabic HTML and app-owned one-use links. The verified free sender is active; the subscription question was declined.
- Verified actual alternative link generation, verification, password reset, same UID and used-code rejection with a disposable provider identity; no application data or existing user changes.

- Calmer charcoal night surfaces and subdued sage accents across public, loading, account and private workspace screens.
- Progressive native owl preparation: a nine-view initial field followed by all 18 views, preserving every original image and geometry resource.
- Actual initial/full GPU and software frame comparisons; background-detail failure coverage.
- Current README, architecture, contributor setup, security reporting, real previews and focused CI.
- Themed Firebase account actions with operation-bound email verification, email recovery and email-change confirmation; one password-recovery flow.

Deployment identity and validation results: [COMPLETION_2026-11-05.md](docs/COMPLETION_2026-11-05.md).

## 2026-11-01 to 2026-11-02

- Product-focused listening studio, approved pointer-following owl, English/Arabic and day/night appearance.
- Centered account flows, original Google mark, same-origin support and themed account-action pages.
- Animated startup with measured preparation, native first-frame checks and explicit still-pose recovery.
- Narrow public caching with private API/account/media bypass.
- Owner-invoked build, qualification, release, evidence and inspected recovery in one conversation.

Older forest, winter and character-flight experiments are historical, not the current visual direction.
