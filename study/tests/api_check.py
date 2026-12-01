"""Local-only integration checks against the built Worker + real local D1.

Uses explicitly synthetic rankings to test access/data handling, NOT model quality.
Run with the preview and its documented dummy .dev.vars configuration.
"""

import argparse
import json
import urllib.error
import urllib.request
import uuid

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--port", type=int, default=5173)
BASE = f"http://127.0.0.1:{parser.parse_args().port}"
ADMIN = "local-preview-admin-only-not-a-production-credential"
WORKER = "local-preview-worker-only-not-a-production-credential"
checks = []
client = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(path, method="GET", value=None, token=None, status=200, origin=BASE):
    headers = {"Origin": origin, "Content-Type": "application/json", "Connection": "close"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(
        BASE + "/api/study/" + path,
        data=json.dumps(value).encode() if value is not None else None,
        headers=headers,
        method=method,
    )
    try:
        response = client.open(request, timeout=30)
    except urllib.error.HTTPError as error:
        response = error
    text = response.read().decode()
    assert response.code == status, (path, response.code, text[:300])
    assert response.headers["cache-control"] == "no-store"
    return json.loads(text)


def check(name):
    checks.append(name)


call("admin/keys", status=401)
call("worker/claim", "POST", {}, status=401)
worker_body = {"testPadding": "x" * 65536}
call("worker/claim", "POST", worker_body, status=413)
assert call("worker/claim", "POST", worker_body, WORKER) == {"idle": True}
call("state", status=401)
call("login", "POST", {"key": "invalid"}, status=401)
call("login", "POST", {"key": "invalid"}, status=403, origin="https://attacker.example")
call("login", "POST", [], status=422)
call("admin/keys", "POST", [], ADMIN, status=422)
check("unauthorized admin/worker/participant and cross-origin login rejected")
keys = call("admin/keys", "POST", {"count": 3, "label": "Synthetic local QA"}, ADMIN)["created"]


def login(key):
    return call("login", "POST", {"key": key})["token"]


token = login(keys[0]["key"])
old = token
token = login(keys[0]["key"])
call("state", token=old, status=401)
check("repeat login invalidates prior session")
call(
    "consent",
    "POST",
    {"version": "cravewise-human-study-2026-10-20-v1", "research": True, "training": False},
    token,
)
participant_id = call("state", token=token)["participantId"]
other = login(keys[1]["key"])
call(
    "consent",
    "POST",
    {"version": "cravewise-human-study-2026-10-20-v1", "research": True, "training": False},
    other,
)
pref = {
    "budget": None,
    "available_ingredients": [],
    "excluded_ingredients": [],
    "restrictions": [],
    "recipe_scope": "all",
    "cook_now": False,
}
call(
    "worker/heartbeat",
    "POST",
    {
        "ready": True,
        "ingredients": ["chicken"],
        "metadata": {
            "catalog_sha256": "synthetic-not-a-model-test",
            "catalog_captured_at": "2026-10-20",
            "price_context": "test",
        },
    },
    WORKER,
)
request = {
    "craving": "Synthetic local test craving",
    "preferences": pref,
    "requestId": str(uuid.uuid4()),
}
search = call("searches", "POST", request, token)
assert call("searches", "POST", request, token)["id"] == search["id"]
call("searches/" + search["id"], token=other, status=404)
job = call("worker/claim", "POST", {}, WORKER)
assert job["id"] == search["id"] and "participant" not in json.dumps(job)
assert call("worker/claim", "POST", {}, WORKER)["idle"]
check("idempotent job creation, ownership and exclusive worker claim")
recipes = [
    {
        "id": i,
        "name": f"Synthetic recipe {i}",
        "all_ingredients": [],
        "instructions": "Test only",
        "craving": {"score": 0.9},
        "description": "diagnostic",
    }
    for i in range(1, 13)
]
result = {
    "baseline_order": list(range(1, 13)),
    "gpu_order": list(range(12, 0, -1)),
    "recipes": recipes,
    "status": "semantic",
    "metadata": {
        "gpu_applied": True,
        "catalog_captured_at": "2026-10-20",
        "minilm_model": "secret-model-label",
    },
    "gpu_metadata": {
        "device": "SYNTHETIC-TEST-NOT-GPU",
        "live_inference": True,
        "policy": "source-verified-top20-v1",
    },
}
call(
    "worker/complete",
    "POST",
    {"id": job["id"], "lease": "wrong", "result": result},
    WORKER,
    status=410,
)
complete = {"id": job["id"], "lease": job["lease"], "result": result}
call("worker/complete", "POST", complete, WORKER)
call("worker/complete", "POST", complete, WORKER)
search = call("searches/" + search["id"], token=token)
arm = search["activeArm"]["id"]
page = call("arms/" + arm, token=token)
assert (
    len(page["recipes"]) == 5
    and "diagnostic" not in json.dumps(page)
    and '"craving"' not in json.dumps(page)
)
data = call("admin/export?searchId=" + search["id"], token=ADMIN)
second = next(a for a in data["arms"] if a["search_id"] == search["id"] and a["position"] == 1)[
    "id"
]
call("arms/" + second, token=token, status=403)
call("arms/" + arm + "?offset=10", token=token, status=422)
call("arms/" + arm, token=other, status=404)
check("blinded top five, sequential reveal, no page skipping and no cross-participant access")
receipt = call("receipt?searchId=" + search["id"], token=token)
assert len(receipt["arms"]) == 1
assert len(json.loads(receipt["arms"][0]["ranking"])) == 5
assert sum(len(json.loads(c["documents"])) for c in receipt["recipeChunks"]) == 5
call("receipt?searchId=" + search["id"], token=other, status=404)
assert (
    "secret-model-label" not in json.dumps(receipt)
    and '"system"' not in json.dumps(receipt)
    and '"first_order"' not in json.dumps(receipt)
    and "diagnostic" not in json.dumps(receipt)
)
notes = "  Original words\n—not rewritten <script>alert(1)</script>  "
call("arms/" + arm + "/notes", "PUT", {"notes": notes}, token)
assert call("arms/" + arm, token=token)["notes"] == notes
next_page = call("arms/" + arm + "?offset=5", token=token)
chosen = next_page["recipes"][1]
call(
    "arms/" + arm + "/judgment",
    "PUT",
    {"recipeId": chosen["id"], "grade": "partial", "notes": notes},
    token,
)
call(
    "arms/" + arm + "/finish",
    "POST",
    {"selectedId": chosen["id"], "outcome": "complete", "notes": "wrong grade"},
    token,
    status=422,
)
search = call(
    "arms/" + arm + "/finish",
    "POST",
    {"selectedId": chosen["id"], "outcome": "partial", "notes": notes},
    token,
)
assert search["submitted"][0]["selectedRank"] == 7
call(
    "arms/" + arm + "/judgment",
    "PUT",
    {"recipeId": chosen["id"], "grade": "complete", "notes": "tamper"},
    token,
    status=409,
)
page = call("arms/" + search["activeArm"]["id"], token=token)
call(
    "arms/" + page["id"] + "/finish",
    "POST",
    {"selectedId": None, "outcome": "none", "notes": "None among five"},
    token,
)
call("searches/" + search["id"] + "/finish", "POST", {"notes": notes}, token)
data = call("admin/export?searchId=" + search["id"], token=ADMIN)
assert next(j for j in data["judgments"] if j["arm_id"] == arm)["notes"] == notes
assert len([j for j in data["judgments"] if j["arm_id"] == arm]) == 1
check("rank-seven partial/none, explicit judgments only, exact notes and submitted lock")
receipt = call("receipt?searchId=" + search["id"], token=token)
assert sorted(len(json.loads(a["ranking"])) for a in receipt["arms"]) == [5, 10]
call("admin/keys/" + keys[0]["id"], "DELETE", {}, ADMIN)
call("state", token=token, status=401)
call("login", "POST", {"key": keys[0]["key"]}, status=401)
assert search["id"] in call("admin/export", token=ADMIN)["searchIds"]
call("withdraw", "POST", {"confirm": "DELETE"}, other)
assert not call("state", token=other, status=401).get("consented")
check(
    "key revocation blocks active session but retains consented records; "
    "withdrawal invalidates session"
)
call("admin/keys/" + keys[1]["id"], "DELETE", {}, ADMIN)
call(
    "admin/withdraw-participant",
    "POST",
    {"participantId": participant_id, "confirm": "wrong"},
    ADMIN,
    status=422,
)
call(
    "admin/withdraw-participant",
    "POST",
    {"participantId": participant_id, "confirm": "DELETE"},
    ADMIN,
)
manifest = call("admin/export", token=ADMIN)
assert search["id"] not in manifest["searchIds"]
assert not any(p["id"] == participant_id for p in manifest["participants"])
assert any(w["participant_id"] == participant_id for w in manifest["withdrawals"])
call("admin/export?searchId=" + search["id"], token=ADMIN, status=404)
# A revoked key stays revoked after deleting its participant and all child rows.
call("login", "POST", {"key": keys[0]["key"]}, status=401)
check(
    "explicit researcher-assisted withdrawal cascades recipes, arms and judgments after revocation"
)
print(json.dumps({"passed": checks, "browserKey": keys[2]["key"]}))
