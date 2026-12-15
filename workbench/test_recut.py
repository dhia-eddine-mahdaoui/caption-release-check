import json, io, zipfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
import store, app, recut


@pytest.fixture
def sample(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    monkeypatch.setenv("REVIEW_KEY", "test-review-password")
    monkeypatch.setenv("VIEW_KEY", "test-view-password")
    return json.loads(Path("recut.json").read_text())


def save(data):
    k = store.submit({"recut": data})
    assert store.work()
    r = store.read(k, True)
    assert r["state"] == "review", r["error"]
    return r


def test_authenticated_round_trip(sample):
    client = TestClient(app.api)
    assert client.get("/api/recut").status_code == 401
    url = "/api/recut"
    auth = ("reviewer", "test-review-password")
    headers = {"X-Workspace": "1"}
    assert client.post(url, json=sample, auth=auth).status_code == 403
    assert (
        client.post(
            url, json=sample, auth=("viewer", "test-view-password"), headers=headers
        ).status_code
        == 403
    )
    key = client.post(url, json=sample, auth=auth, headers=headers).json()["id"]
    store.work()
    assert client.get("/api/jobs", auth=auth).json()["jobs"][0]["id"] == key
    r = store.read(key)
    assert r["state"] == "review"
    first = r["result"]["rows"][0]["id"]
    store.decide(key, "reviewer", 0, "hold", first, "Check evidence")
    with pytest.raises(ValueError):
        store.decide(key, "reviewer", 0, "accept", first, "Race")
    with pytest.raises(ValueError):
        store.decide(key, "reviewer", 1, "approve")
    assert client.get("/api/jobs/" + key + "/rows.csv", auth=auth).status_code == 200


def test_pure_analysis_matches_worker(sample):
    assert recut.analyse(sample)["rows"] == save(sample)["result"]["rows"]


def test_release(sample):
    r = save(sample)
    k = r["id"]
    with pytest.raises(ValueError):
        recut.release(r)
    assert r["result"]["metrics"]["Transferred"] == 4
    n = 0
    for row in r["result"]["rows"]:
        if row["issue"]:
            store.decide(k, "reviewer", n, "accept", row["id"], "Edited " + row["lang"])
            n += 1
    store.decide(k, "reviewer", n, "approve")
    z = zipfile.ZipFile(io.BytesIO(recut.release(store.read(k))))
    assert b"Edited fr" in z.read("fr.vtt") and b"00:00:00.000" in z.read("fr.vtt")
    assert b"Mesurez le panneau" not in z.read("fr.vtt")
    assert set(json.loads(z.read("manifest.json"))["tracks"]) == {"fr", "es"}


def test_repeated_dialogue(sample):
    sample["original"] = sample["original"].replace(
        "Mark the centre.", "Check the drawing."
    )
    assert recut.analyse(sample)["rows"][0]["issue"]


def test_filename_safety(sample):
    sample["languages"]["../file"] = sample["original"]
    with pytest.raises(ValueError):
        recut.analyse(sample)


def test_video_binding(sample):
    import hashlib

    raw = b"fixture bytes only"
    key = store.submit({"recut": sample}, file=io.BytesIO(raw))
    store.work()
    assert store.read(key)["result"]["video"] == hashlib.sha256(raw).hexdigest()
    with pytest.raises(ValueError):
        store.decide(key, "reviewer", 0, "accept", "fr-2", "00 --> 02")
