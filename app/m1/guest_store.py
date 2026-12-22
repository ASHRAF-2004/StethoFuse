"""Guest access: one click gives a visitor a private staff account and a private analyst account for a short time.

A guest account is an ordinary af_users row, so every permission rule stays the same. Its provider_uid is
"guest:" + the hash of its token, so it cannot be a Firebase account and the token itself is never stored.
Both accounts of one visitor have the same made-up email address. They can share only with each other.
"""
from __future__ import annotations

import hashlib
import secrets
import time
from contextlib import suppress
from threading import Lock
from uuid import uuid4

from fastapi import HTTPException

from app.access_foundation import AccessDenied, VerifiedIdentity
from .media import failure

LIFETIME = 3 * 3600  # seconds; for visitors who close the browser without logging out
MAX_ACTIVE = 30  # visitors at one time
MAX_PER_HOUR = 60
MAX_RECORDINGS = 3  # for one visitor, both roles together
REMOVAL = Lock()  # sign-out and the regular round must not remove the same guest together
GUESTS = "provider_uid LIKE 'guest:%'"


def is_guest(row) -> bool:
    return row["provider_uid"].startswith("guest:")


class GuestStore:
    def create_guest(self):
        now, pair, accounts = int(time.time()), uuid4().hex, {}
        with self._connection(write=True) as db:
            active = db.execute(f"SELECT COUNT(DISTINCT email) FROM af_users WHERE {GUESTS} AND status='active' AND created_at>?", (now - LIFETIME,)).fetchone()[0]
            recent = db.execute("SELECT COUNT(DISTINCT target_id) FROM af_audit WHERE action='guest.created' AND created_at>?", (now - 3600,)).fetchone()[0]
            if active >= MAX_ACTIVE or recent >= MAX_PER_HOUR:
                raise failure(429, "guest_limit", "All guest places are in use. Try again later or create an account.")
            for role, name in (("healthcare_staff", "Guest staff"), ("audio_analyst", "Guest analyst")):
                token, user_id = "guest." + secrets.token_urlsafe(32), uuid4().hex
                uid = "guest:" + hashlib.sha256(token.encode()).hexdigest()
                db.execute("INSERT INTO af_users(id,provider_uid,email,display_name,role,status,email_verified,created_at,updated_at) "
                           "VALUES (?,?,?,?,?,'active',1,?,?)", (user_id, uid, f"guest-{pair}@guest.invalid", name, role, now, now))
                self._audit(db, user_id, "guest.created", pair)
                accounts[role] = {"uid": uid, "token": token}
        return {"accounts": accounts, "expires_at": now + LIFETIME}

    def guest_identity(self, token):
        """The guest behind a token, or None when it is wrong, ended or too old."""
        uid = "guest:" + hashlib.sha256(token.encode()).hexdigest()
        with self._connection() as db:
            row = db.execute("SELECT email FROM af_users WHERE provider_uid=? AND status='active' AND created_at>?", (uid, int(time.time()) - LIFETIME)).fetchone()
        return VerifiedIdentity(uid, row["email"], True) if row else None

    def guest_details(self, identity):
        with self._connection() as db:
            actor = self._actor(db, identity)
            if not is_guest(actor):
                return None
            partner = db.execute("SELECT handle FROM af_users WHERE email=? AND id<>?", (actor["email"], actor["id"])).fetchone()
            return {"expires_at": actor["created_at"] + LIFETIME, "partner_handle": partner["handle"], "max_recordings": MAX_RECORDINGS}

    def _check_guest_limit(self, db, actor):
        if is_guest(actor) and db.execute("SELECT COUNT(*) FROM af_recordings r JOIN af_users u ON u.id=r.owner_id WHERE u.email=?", (actor["email"],)).fetchone()[0] >= MAX_RECORDINGS:
            raise failure(409, "guest_recording_limit", f"A guest can save {MAX_RECORDINGS} recordings. Create an account to save more.")

    @staticmethod
    def _can_meet(db, first_id, second_id):
        """Guests meet only their own second account, and registered people never meet guests."""
        first, second = ({"guest": row["email"]} if is_guest(row) else {} for row in
                         (db.execute("SELECT provider_uid,email FROM af_users WHERE id=?", (value,)).fetchone() for value in (first_id, second_id)))
        return first == second

    def _recipient_by_handle(self, db, actor, handle):
        found = super()._recipient_by_handle(db, actor, handle)
        return found if found and self._can_meet(db, actor["id"], found["id"]) else None

    def _grant_access(self, db, identity, recording_id, recipient_id, **scope):
        actor = self._actor(db, identity)
        self._active_user(db, recipient_id)
        if not self._can_meet(db, actor["id"], recipient_id):
            raise AccessDenied("Access denied.")
        return super()._grant_access(db, identity, recording_id, recipient_id, **scope)

    def end_guest(self, identity, private_root):
        with self._connection(write=True) as db:
            actor = self._actor(db, identity)
            if not is_guest(actor):
                raise AccessDenied("Access denied.")
            db.execute(f"UPDATE af_users SET status='disabled' WHERE email=? AND {GUESTS}", (actor["email"],))
        with suppress(HTTPException):  # access is closed; the regular round tries the files again
            self.remove_ended_guests(private_root)

    def remove_ended_guests(self, private_root):
        """Delete every ended or expired guest. One with sounds being processed waits for the next round."""
        with REMOVAL:
            self._remove_ended_guests(private_root)

    def _remove_ended_guests(self, private_root):
        with self._connection(write=True) as db:
            db.execute(f"UPDATE af_users SET status='disabled' WHERE {GUESTS} AND status='active' AND created_at<=?", (int(time.time()) - LIFETIME,))
            ended = db.execute(f"SELECT id,email FROM af_users WHERE {GUESTS} AND status='disabled'").fetchall()
        # A finished deletion clears the email; "" goes last because the other account may still point to it.
        problem = None
        for email in sorted({row["email"] for row in ended}, reverse=True):
            try:
                self._remove_guest([row["id"] for row in ended if row["email"] == email], private_root)
            except HTTPException as error:
                problem = error  # one unavailable file must not keep the other guests' data
        if problem:
            raise problem

    def _remove_guest(self, user_ids, private_root):
        with self._connection(write=True) as db:
            if any(self._is_processing(db, user_id) for user_id in user_ids):
                return
            for user_id in user_ids:
                self._journal_deletion(db, user_id)
        for user_id in user_ids:
            self.finish_account_deletion(user_id, private_root)
        with self._connection(write=True) as db:
            for user_id in user_ids:
                db.execute("DELETE FROM m1_preferences WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM af_users WHERE id=?", (user_id,))
