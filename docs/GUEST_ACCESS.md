# Guest access

**Try as a guest** on the sign-in page lets a visitor test the live application without an account. Every function
is the real one: upload, separation, analysis, report, sharing and review.

**Status:** live since 23 December 2026.

## What a visitor gets

- Two private temporary accounts: healthcare staff (starts here) and audio analyst. The banner in the workspace
  switches between them.
- A sample recording on the upload page, for visitors without a WAV file. It is the public listening sample.
- At most three recordings for one visitor. The limit covers both accounts.
- Sharing only between the visitor's own two accounts. Guests cannot find or contact registered people or other
  guests, and registered people cannot share with a guest.

There is no guest administrator, and an administrator cannot change a guest account.

## When the data is deleted

- **At sign-out:** both accounts close at once. The recordings, results, notes, sharing, settings and accounts are then deleted.
- **After three hours:** for visitors who only close the browser. The server looks for ended guests every five minutes.
- When a recording is being processed at sign-out, access still closes at once. The deletion follows after that job.

The security log keeps the event names, times and internal references, without content. Encrypted server backups
follow the existing backup policy.

## How it works

A guest account is an ordinary row in `af_users`, so all permission checks are the same as for registered people.
Its `provider_uid` is `guest:` and the SHA-256 of a random token. The token itself is never stored on the server;
the browser keeps it in session storage, which ends with the tab. No database change is needed.

Limits against misuse are in `app/m1/guest_store.py`: 30 visitors at one time and 60 new visitors in one hour.
Separations of registered people always run before those of guests.

Tests: `tests/test_m1_guest.py` and `frontend/tests/guest-access.mjs`.
