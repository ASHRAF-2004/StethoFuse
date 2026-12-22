"""Guest access: two private accounts, limits, no contact with registered people, and nothing left after log-out."""
import json
import sqlite3
import time

import pytest

from app.access_foundation import AccessDenied, Role
from app.m1 import guest_store
from test_m1_api import auth, env, grant, upload  # noqa: F401 (env is a fixture)


def start(env):
    response = env.client.post("/api/guest", json={})
    assert response.status_code == 201, response.text
    return {role: {"Authorization": "Bearer " + account["token"]} for role, account in response.json()["accounts"].items()}


def account(env, headers):
    response = env.client.post("/api/auth/session", json={}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def end(env, headers):
    return env.client.post("/api/guest/end", json={}, headers=headers)


def rows(env, table):
    with sqlite3.connect(env.settings.database) as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def send(env, headers):
    from test_m1_api import wav_bytes
    return env.client.post("/api/recordings", headers=headers, files={"file": ("sound.wav", wav_bytes(), "audio/wav")})


def test_guest_can_share_with_own_analyst_and_everything_goes_at_log_out(env):
    tables = ("af_users", "af_recordings", "af_resources", "af_grants", "m1_files", "m1_recording_data", "m1_jobs", "m1_reviews", "m1_preferences")
    kept = upload(env)
    before = {table: rows(env, table) for table in tables}
    files = set(env.settings.private_storage.iterdir())
    guest = start(env)
    staff, analyst = guest["healthcare_staff"], guest["audio_analyst"]
    me, partner = account(env, staff), account(env, analyst)
    assert (me["user"]["role"], partner["user"]["role"]) == ("healthcare_staff", "audio_analyst")
    assert me["guest"]["partner_handle"] == partner["user"]["handle"] and not me["capabilities"]["account_deletion"]
    record = send(env, staff).json()
    assert env.client.get(f"/api/recordings/{record['id']}", headers=analyst).status_code == 403
    found = env.client.post(f"/api/recordings/{record['id']}/sharing-recipient", headers=staff, json={"handle": partner["user"]["handle"]}).json()
    shared = env.client.post(f"/api/recordings/{record['id']}/grants", headers=staff, json={
        "recipient_handle": found["handle"], "recipient_public_id": found["public_id"], "permission": "review", "resource_id": record["original_resource_id"]})
    assert shared.status_code == 201, shared.text
    review = env.client.put(f"/api/assignments/{shared.json()['id']}/review", headers=analyst, json={"decision": "accepted", "notes": "Clear."})
    assert review.status_code == 200, review.text
    assert end(env, analyst).status_code == 204  # either role ends both
    for headers in (staff, analyst):
        assert env.client.get("/api/auth/me", headers=headers).status_code == 401
    assert {table: rows(env, table) for table in tables} == before
    assert set(env.settings.private_storage.iterdir()) == files
    assert env.client.get(f"/api/recordings/{kept['id']}", headers=auth()).status_code == 200


def test_guests_and_registered_people_never_meet(env):
    first, second = start(env), start(env)
    stranger = account(env, second["audio_analyst"])["user"]
    own, record = upload(env), send(env, first["healthcare_staff"]).json()
    for headers, recording, target in ((auth(), own["id"], stranger), (first["healthcare_staff"], record["id"], stranger),
                                       (first["healthcare_staff"], record["id"], env.users["analyst"])):
        assert env.client.post(f"/api/recordings/{recording}/sharing-recipient", headers=headers, json={"handle": target["handle"]}).status_code == 404
        assert env.client.post(f"/api/recordings/{recording}/grants", headers=headers, json={"recipient_id": target["id"]}).status_code == 403
    assert env.client.get(f"/api/recordings/{own['id']}", headers=first["audio_analyst"]).status_code == 403
    assert env.client.get("/api/admin/users", headers=first["healthcare_staff"]).status_code == 403
    listed = env.client.get("/api/admin/users", headers=auth("admin")).json()
    assert {user["email"] for user in listed["items"]} == {user["email"] for user in env.users.values()}
    with pytest.raises(AccessDenied):
        env.store.change_account(env.verifier.identities["admin"], stranger["id"], confirmed_target_id=stranger["id"], role=Role.ADMIN)
    assert end(env, auth()).status_code == 403  # a registered account cannot be ended this way
    assert env.client.get("/api/auth/me", headers=auth()).status_code == 200


def test_limits_expiry_and_wrong_tokens(env, monkeypatch):
    guest = start(env)
    for index in range(guest_store.MAX_RECORDINGS):
        assert send(env, guest["healthcare_staff" if index else "audio_analyst"]).status_code == 201
    files = set(env.settings.private_storage.iterdir())
    refused = send(env, guest["healthcare_staff"])
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "guest_recording_limit"
    assert set(env.settings.private_storage.iterdir()) == files  # the refused upload leaves no file
    for token in ("guest.", "guest.wrong", guest["healthcare_staff"]["Authorization"][7:] + "x"):
        assert env.client.get("/api/auth/me", headers={"Authorization": "Bearer " + token}).status_code == 401
    monkeypatch.setattr(guest_store, "MAX_ACTIVE", 1)
    assert env.client.post("/api/guest", json={}).json()["detail"]["code"] == "guest_limit"
    later = time.time() + guest_store.LIFETIME + 1
    monkeypatch.setattr(guest_store.time, "time", lambda: later)
    assert env.client.get("/api/auth/me", headers=guest["healthcare_staff"]).status_code == 401
    env.store.remove_ended_guests(env.settings.private_storage)
    assert rows(env, "af_users") == len(env.users) and not any(env.settings.private_storage.iterdir())
    assert start(env)
    monkeypatch.setattr(guest_store, "MAX_ACTIVE", 30)
    monkeypatch.setattr(guest_store, "MAX_PER_HOUR", 1)
    assert env.client.post("/api/guest", json={}).status_code == 429


def test_log_out_during_processing_closes_access_now_and_deletes_later(env):
    guest = start(env)
    staff = guest["healthcare_staff"]
    record = send(env, staff).json()
    waiting = upload(env)
    identity = env.store.guest_identity(staff["Authorization"][7:])
    env.store.request_separation(identity, record["id"])
    env.store.request_separation(env.verifier.identities["owner"], waiting["id"])
    first = env.store.claim_job()
    assert first["recording_id"] == waiting["id"]  # registered people first, although the guest asked earlier
    job = env.store.claim_job()
    assert job["recording_id"] == record["id"]
    assert end(env, staff).status_code == 204
    assert env.client.get("/api/auth/me", headers=staff).status_code == 401
    assert rows(env, "af_recordings") == 2  # the worker still reads the file
    with pytest.raises(AccessDenied):
        env.store.complete_job(job, {}, {"input_artifact_sha256": "0" * 64})
    assert env.store.fail_job(job, "result_persistence_failed", "result_persistence")
    env.store.remove_ended_guests(env.settings.private_storage)
    assert rows(env, "af_recordings") == 1 and rows(env, "af_users") == len(env.users)
    with sqlite3.connect(env.settings.database) as db:
        assert "guest-" not in json.dumps(db.execute("SELECT * FROM af_users").fetchall())


def test_one_blocked_file_does_not_stop_other_guests(env, monkeypatch):
    blocked, other = start(env), start(env)
    send(env, blocked["healthcare_staff"]), send(env, other["healthcare_staff"])
    uid = env.store.guest_identity(blocked["healthcare_staff"]["Authorization"][7:]).uid
    with sqlite3.connect(env.settings.database) as db:
        blocked_id = db.execute("SELECT id FROM af_users WHERE provider_uid=?", (uid,)).fetchone()[0]
    finish = env.store.finish_account_deletion

    def refuse(user_id, root):
        if user_id == blocked_id:
            raise guest_store.failure(503, "deletion_pending", "Storage unavailable.")
        return finish(user_id, root)

    monkeypatch.setattr(env.store, "finish_account_deletion", refuse)
    for guest in (blocked, other):
        assert end(env, guest["audio_analyst"]).status_code == 204
        assert env.client.get("/api/auth/me", headers=guest["healthcare_staff"]).status_code == 401
    assert rows(env, "af_recordings") == 1
    with pytest.raises(guest_store.HTTPException):
        env.store.remove_ended_guests(env.settings.private_storage)  # the regular round reports it
    monkeypatch.setattr(env.store, "finish_account_deletion", finish)
    env.store.remove_ended_guests(env.settings.private_storage)
    assert rows(env, "af_users") == len(env.users) and not any(env.settings.private_storage.iterdir())


def test_regular_removal_survives_an_unexpected_error(monkeypatch):
    import asyncio
    from app.m1 import api
    calls = []

    class Store:
        def remove_ended_guests(self, root):
            calls.append(root)
            raise RuntimeError("unexpected")

    async def run():
        real_sleep = asyncio.sleep
        monkeypatch.setattr(api.asyncio, "sleep", lambda _seconds: real_sleep(0))
        task = asyncio.create_task(api.remove_guests_regularly(Store(), "root"))
        while len(calls) < 3:
            await real_sleep(0.01)
        task.cancel()

    asyncio.run(run())
    assert len(calls) >= 3
