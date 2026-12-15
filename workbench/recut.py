"""Conservative, language-independent subtitle transfer between two cuts."""

import hashlib, re, json, unicodedata
from collections import Counter
from difflib import SequenceMatcher
from domain import parse, validate, write_vtt, stamp


def norm(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def cues(raw):
    c = parse(raw)
    validate(c)
    if any(x["end"] > y["start"] for x, y in zip(c, c[1:])):
        raise ValueError("Overlapping or unsorted cues require manual alignment")
    return c


def analyse(batch: dict) -> dict:
    """Find safe transfers and cues that require translation for a new cut."""
    a, b = map(cues, [batch["original"], batch["recut"]])
    if not 1 <= len(batch["languages"]) <= 24:
        raise ValueError("Choose 1–24 languages")
    x, y = [[norm(c["text"]) for c in track] for track in (a, b)]
    left, right = Counter(x), Counter(y)
    matches = {}
    related = {}
    for op, i, j, k, l in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        if op == "equal":
            for t in range(k, l):
                related[t] = i + t - k
                if left[y[t]] == right[y[t]] == 1:
                    matches[t] = related[t]
        if op == "replace" and j - i == l - k:
            for t in range(k, l):
                related[t] = i + t - k
    rows = []
    for lang, track in sorted(batch["languages"].items()):
        if not re.fullmatch("[a-z]{2,3}(-[A-Za-z0-9]{2,8})?", lang):
            raise ValueError("Use language codes such as fr or en-CA")
        target = cues(track)
        from bisect import bisect_left, bisect_right

        starts = [t["start"] for t in target]
        aligned = {}
        for i, c in enumerate(a):
            aligned[i] = [
                t
                for t in target[
                    bisect_left(starts, c["start"] - 0.121) : bisect_right(
                        starts, c["start"] + 0.121
                    )
                ]
                if max(abs(t[v] - c[v]) for v in ("start", "end")) <= 0.12
            ]
        counts = Counter(id(t) for ts in aligned.values() for t in ts)
        for pos, c in enumerate(b):
            idx = related.get(pos)
            options = aligned.get(idx, [])
            single = len(options) == 1 and counts[id(options[0])] == 1
            safe = pos in matches and single
            reason = (
                "Transferred"
                if safe
                else "New dialogue"
                if idx is None
                else "Text changed"
                if x[idx] != y[pos]
                else "Ambiguous timing"
                if not single
                else "Repeated phrase"
            )
            row = dict(
                id=f"{lang}-{pos + 1}",
                subject=f"{lang.upper()}   {stamp(c['start'])}",
                issue=not safe,
                finding=reason,
                evidence=c["text"],
                lang=lang,
                start=c["start"],
                end=c["end"],
                previous=a[idx]["text"] if idx is not None else "",
                suggestion=options[0]["text"] if single else "",
                offset=round(c["start"] - a[idx]["start"], 3)
                if idx is not None
                else None,
            )
            rows.append(row)
    return dict(
        rows=rows,
        metrics={
            "Languages": len(batch["languages"]),
            "New cut": len(b),
            "Transferred": sum(not r["issue"] for r in rows),
            "Needs translation": sum(r["issue"] for r in rows),
        },
    )


def run(batch, out):
    r = analyse(batch)
    r["cut"] = hashlib.sha256(batch["recut"].encode()).hexdigest()
    media = out.parent / "media"
    if media.exists():
        with media.open("rb") as stream:
            r["video"] = hashlib.file_digest(stream, "sha256").hexdigest()
    (out / "review.json").write_text(
        json.dumps([x for x in r["rows"] if x["issue"]], ensure_ascii=False, indent=2)
    )
    return r


def release(saved):
    import zipfile, io

    if saved["state"] != "approved":
        raise ValueError("Approve the cut first")
    r = saved["result"]
    buf = io.BytesIO()
    manifest = dict(
        run=saved["id"],
        video_sha256=r.get("video"),
        transcript_sha256=r["cut"],
        tracks={},
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for lang in sorted({x["lang"] for x in r["rows"]}):
            track = []
            for row in r["rows"]:
                if row["lang"] != lang:
                    continue
                d = saved["reviews"].get(row["id"], {})
                text = (
                    d.get("note", "").strip() if d.get("decision") == "accept" else ""
                )
                if row["issue"] and not text:
                    raise ValueError("Missing translation")
                if "\n\n" in text or "\r" in text or "-->" in text:
                    raise ValueError("Invalid caption text")
                track.append(
                    dict(
                        start=row["start"],
                        end=row["end"],
                        text=text or row["suggestion"],
                    )
                )
            raw = write_vtt(track).encode()
            manifest["tracks"][lang] = hashlib.sha256(raw).hexdigest()
            z.writestr(lang + ".vtt", raw)
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
    return buf.getvalue()
