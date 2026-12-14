"""Queue a folder of audio or video recordings. Start a worker separately."""

from pathlib import Path
import argparse, json
import store


def enqueue(directory, language, rate):
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.suffix.lower() not in {
            ".mp4",
            ".m4a",
            ".webm",
            ".mp3",
            ".flac",
            ".wav",
            ".ogg",
        }:
            continue
        with path.open("rb") as f:
            key = store.submit(
                {"filename": path.name, "language": language, "rate_per_hour": rate},
                "batch",
                file=f,
            )
        yield {"file": path.name, "run": key}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--language", default="en")
    p.add_argument("--hourly-compute-rate", type=float, default=0.0)
    a = p.parse_args()
    for result in enqueue(a.directory, a.language, a.hourly_compute_rate):
        print(json.dumps(result))
