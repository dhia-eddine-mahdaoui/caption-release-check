from domain import evaluate, parse, align, write_vtt, SAMPLE
import pytest


def test_false_alignment():
    t = [{"start": 1, "end": 12, "text": "Wrong"}]
    r = evaluate(parse(SAMPLE["source"]), t)
    assert r["metrics"]["Timing coverage"] == "100.0%"
    assert sum("mismatch" in x["finding"] for x in r["rows"]) == 3


def test_anchors():
    assert align([dict(start=1, end=3)], [[1, 2], [3, 6]])[0]["end"] == 6


def test_bad_anchors():
    with pytest.raises(ValueError):
        align([], [[1, 2], [2, 1]])


def test_srt():
    assert parse("1\n00:00:02,500 --> 00:00:03,000\nBonjour")[0]["start"] == 2.5


def test_roundtrip():
    t = parse(SAMPLE["source"])
    assert parse(write_vtt(t)) == t


def test_coverage_not_doubled():
    t = parse(SAMPLE["source"])
    assert evaluate(t, t + t)["metrics"]["Timing coverage"] == "100.0%"


def test_cross_language():
    t = parse(SAMPLE["source"])
    assert not evaluate(t, [x | {"text": "Hola"} for x in t], False)["metrics"][
        "Review"
    ]


def test_speaker_overlap():
    from speakers import label

    assert (
        label([(0, 2, "A"), (2, 7, "B")], [dict(start=1, end=4)])[0]["speaker"] == "B"
    )


def test_term_replacement(tmp_path):
    from domain import process

    r = process(SAMPLE | {"glossary": {"machine shop": "workshop"}}, tmp_path)
    assert "workshop" in r["target"][0]["text"]
