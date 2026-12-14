"""Optional local diarization using a previously provisioned pyannote pipeline."""

import os


def identify(wav, cues):
    from pyannote.audio import Pipeline

    path = os.environ.get("DIARIZATION_MODEL")
    if not path:
        raise ValueError("Set DIARIZATION_MODEL to your local pipeline folder")
    model = Pipeline.from_pretrained(path)
    annotation = model(str(wav))
    turns = getattr(annotation, "speaker_diarization", annotation)
    timeline = [
        (turn.start, turn.end, speaker)
        for turn, _, speaker in turns.itertracks(yield_label=True)
    ]
    return label(timeline, cues)


def label(timeline, cues):
    result = []
    for cue in cues:
        overlap, speaker = max(
            (
                (min(end, cue["end"]) - max(start, cue["start"]), speaker)
                for start, end, speaker in timeline
            ),
            default=(0, ""),
        )
        result.append(cue | {"speaker": speaker if overlap > 0 else "Unassigned"})
    return result
