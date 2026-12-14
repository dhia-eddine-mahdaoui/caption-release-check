"""Audio ingest, timestamp alignment and review. No remote service by default."""

from pathlib import Path
import os, subprocess, json, re, wave, math, statistics, html
import webvtt
from rapidfuzz.fuzz import ratio

NAME = "Caption Desk"
SAMPLE = json.loads(Path(__file__).with_name("sample.json").read_text())


def parse(track):
    if isinstance(track, list):
        return track
    if not track.strip().startswith("WEBVTT"):
        track = "WEBVTT\n\n" + re.sub(
            r"(\d\d:\d\d:\d\d),(\d{3})", r"\1.\2", track.strip()
        )
    return [
        dict(start=seconds(c.start), end=seconds(c.end), text=c.text)
        for c in webvtt.from_string(track)
    ]


def seconds(s):
    h, m, v = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(v)


def stamp(t):
    n = round(t * 1000)
    return f"{n // 3600000:02}:{n // 60000 % 60:02}:{n // 1000 % 60:02}.{n % 1000:03}"


def write_vtt(cues):
    return (
        "WEBVTT\n\n"
        + "\n\n".join(
            stamp(c["start"])
            + " --> "
            + stamp(c["end"])
            + "\n"
            + html.escape(c["text"])
            for c in cues
        )
        + "\n"
    )


def validate(cues):
    if not 1 <= len(cues) <= 3000:
        raise ValueError("Supply 1–3000 cues")
    for c in cues:
        if not 0 <= c["start"] < c["end"] <= 86400 or not c["text"].strip():
            raise ValueError("Invalid cue bounds or missing dialogue")


def align(cues, anchors):
    points = sorted(anchors)
    if not points:
        return cues
    if len(points) == 1:
        points.append([points[0][0] + 1, points[0][1] + 1])
    if any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(points, points[1:])):
        raise ValueError("Anchors must increase on both tracks")

    def adjust(t):
        for a, b in zip(points, points[1:]):
            if t <= b[0]:
                break
        return round(a[1] + (t - a[0]) * (b[1] - a[1]) / (b[0] - a[0]), 3)

    return [c | {"start": adjust(c["start"]), "end": adjust(c["end"])} for c in cues]


def evaluate(source, target, same=True):
    validate(source)
    validate(target)
    rows = []
    total = 0
    covered = 0
    last = -1
    ordered = sorted(target, key=lambda c: c["start"])
    for i, t in enumerate(target):
        flags = []
        duration = t["end"] - t["start"]
        speed = len(t["text"]) / duration
        if speed > 20:
            flags.append("Fast reading")
        if (
            max(map(len, t["text"].splitlines())) > 42
            or len(t["text"].splitlines()) > 2
        ):
            flags.append("Line length")
        if duration > 6 or duration < 0.65:
            flags.append("Duration")
        if t["start"] < last:
            flags.append("Overlap or order")
        last = max(last, t["end"])
        if not any(c["start"] < t["end"] and c["end"] > t["start"] for c in source):
            flags.append("Outside speech")
        rows.append(
            dict(
                id="t" + str(i),
                subject=stamp(t["start"]),
                issue=bool(flags),
                finding=", ".join(flags) or "Ready",
                evidence=t["text"],
                speed=round(speed, 2),
                **t,
            )
        )
    for i, c in enumerate(source):
        cursor = c["start"]
        amount = 0
        matches = []
        for t in ordered:
            if t["start"] >= c["end"]:
                break
            if t["end"] <= c["start"]:
                continue
            matches.append(t["text"])
            end = min(t["end"], c["end"])
            amount += max(0, end - max(cursor, t["start"]))
            cursor = max(cursor, end)
        length = c["end"] - c["start"]
        covered += amount
        total += length
        flags = []
        if amount / length < 0.8:
            flags.append("Speech gap")
        if same and ratio(c["text"].casefold(), " ".join(matches).casefold()) < 65:
            flags.append("Dialogue mismatch")
        if flags:
            rows.append(
                dict(
                    id="s" + str(i),
                    subject="Source " + stamp(c["start"]),
                    finding=", ".join(flags),
                    evidence=c["text"],
                    issue=True,
                    start=c["start"],
                    end=c["end"],
                )
            )
    return dict(
        rows=rows,
        metrics={
            "Cues": len(target),
            "Timing coverage": f"{covered / total:.1%}",
            "Review": sum(r["issue"] for r in rows),
            "Duration": stamp(max(c["end"] for c in target)),
        },
        target=target,
        source=source,
    )


def transcribe(file, out, language):
    import imageio_ffmpeg
    from faster_whisper import WhisperModel

    binary = imageio_ffmpeg.get_ffmpeg_exe()
    wav = out / "audio.wav"
    subprocess.run(
        [
            binary,
            "-v",
            "error",
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe",
            "-format_whitelist",
            "mov,mp4,m4a,3gp,3g2,mj2,wav,flac,mp3,matroska,webm,ogg",
            "-i",
            str(file),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-t",
            "1801",
            str(wav),
        ],
        timeout=300,
        check=True,
    )
    with wave.open(str(wav)) as f:
        if f.getnframes() > 1800 * 16000:
            raise ValueError("Split media into segments of 30 minutes or less")
    model = WhisperModel(
        os.getenv("WHISPER_MODEL", "tiny.en"),
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
    )
    parts, info = model.transcribe(str(wav), language=language, word_timestamps=True)
    cues = []
    words = []
    buffer = []
    for seg in parts:
        for w in seg.words or []:
            words.append(
                dict(text=w.word, start=w.start, end=w.end, confidence=w.probability)
            )
            buffer.append(w)
            if (
                w.end - buffer[0].start >= 3
                or w.word.rstrip().endswith((".", "!", "?", ","))
                or w == seg.words[-1]
            ):
                cues.append(
                    dict(
                        start=buffer[0].start,
                        end=max(buffer[0].start + 0.01, w.end),
                        text="".join(x.word for x in buffer).strip(),
                    )
                )
                buffer = []
    (out / "words.json").write_text(json.dumps(words, indent=2))
    return cues, info.duration


def process(data, out):
    import time

    start = time.monotonic()
    file = out.parent / "media"
    duration = 0
    if file.exists() and not data.get("source"):
        source, duration = transcribe(file, out, data.get("language", "en"))
    else:
        source = parse(data["source"])
    if data.get("diarize"):
        from speakers import identify

        if not (out / "audio.wav").exists():
            raise ValueError("Diarization requires a new media transcription")
        source = identify(out / "audio.wav", source)
    target = parse(data["target"]) if data.get("target") else source
    target = align(target, data.get("anchors", []))
    if data.get("translation"):
        import httpx

        endpoint = os.getenv("TRANSLATOR_URL")
        if not endpoint:
            raise ValueError(
                "Set a trusted LibreTranslate endpoint before enabling translation"
            )
        rendered = []
        for i in range(0, len(target), 25):
            chunk = target[i : i + 25]
            r = httpx.post(
                endpoint,
                json={
                    "q": [c["text"] for c in chunk],
                    "source": data["language"],
                    "target": data["translation"],
                    "format": "text",
                },
                timeout=60,
            )
            r.raise_for_status()
            for c, line in zip(chunk, r.json()["translatedText"], strict=True):
                rendered.append(c | {"text": line})
        target = rendered
    for a, b in data.get("glossary", {}).items():
        if not a:
            raise ValueError("Empty glossary key")
        target = [c | {"text": c["text"].replace(a, b)} for c in target]
    result = evaluate(
        source, target, data.get("same_language", True) and not data.get("translation")
    )
    result["audio_seconds"] = duration
    result["processing_seconds"] = round(time.monotonic() - start, 3)
    result["estimated_cost"] = round(
        result["processing_seconds"] * float(data.get("rate_per_hour", 0)) / 3600, 5
    )
    result["has_media"] = file.exists()
    (out / "translation.vtt").write_text(write_vtt(target))
    (out / "source.vtt").write_text(write_vtt(source))
    return result


def inspect_data(
    source: str, target: str, anchors: list[list[float]], same_language: bool = True
) -> dict:
    """Review SRT or VTT text and preview piecewise alignment from target-to-source anchors."""
    return evaluate(parse(source), align(parse(target), anchors), same_language)
