# Caption Desk

## Transcribe recordings and review subtitle edits

Media staff can submit a recording for local transcription, compare the transcript with an SRT or WebVTT translation and inspect timing conflicts. Reviewers can correct one cue and keep the earlier track for comparison. Each completed run includes the two WebVTT files and, for new transcriptions, word timestamps and model confidence.

![Caption Desk review workspace](workbench/docs/workspace.png)

[Mobile view](workbench/docs/mobile.png) · [Integration results](workbench/docs/verification.json) · [Example input](workbench/sample.json) · [Workflow tests](workbench/test_flow.py)

## Start locally

Use Python 3.12 on Linux. The API and worker share a local SQLite database. Use a fresh, private workspace for each installation.

```bash
cd workbench
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pytest -q
export REVIEW_KEY="$(openssl rand -hex 18)"
echo "$REVIEW_KEY"
python app.py sample
python app.py serve
```

Open http://127.0.0.1:8080 and sign in as reviewer with the generated key. Use at least 16 random ASCII characters per key. Set a different VIEW_KEY to enable a read-only viewer. Keep this behind localhost or an SSH tunnel. The roles use shared HTTP Basic credentials. This is a single-team reference deployment without individual identity management.

For Docker, set REVIEW_KEY and run `docker compose up --build` inside workbench. Visit http://127.0.0.1:8811. Compose gives the API and separate worker one persistent volume.

## Working with media

- For local speech recognition set WHISPER_MODEL to a compatible faster-whisper directory or model name. The default tiny.en requires a download on first use. Use a multilingual model for other languages. Files are decoded to 16 kHz mono with FFmpeg. Maximum 250 MB and 30 minutes per recording.
- Run `python batch.py recordings/ --language en --hourly-compute-rate 0.60` to queue a directory. A worker must run against the same workspace. The estimate multiplies measured processing time by your supplied rate. It excludes provider fees.
- Anchors are pairs of seconds [target, source]. One applies a global offset, multiple anchors interpolate piecewise drift. Timing coverage is computed by merging overlapping target intervals. Same-language comparison uses string similarity. A different-language track requires human translation review.
- Supply a glossary as a JSON map of literal substitutions. To translate, explicitly set TRANSLATOR_URL to a trusted LibreTranslate endpoint ending in /translate and choose a target language. This transfers the subtitle text to that endpoint. Translation is off by default.
- Speaker labels are optional. Install pyannote.audio separately and provision a compatible local pipeline in DIARIZATION_MODEL before selecting the option. The assignment algorithm uses the longest overlap. Speaker labels do not establish identity.

## Test evidence

An 11-second public audio sample was decoded and transcribed on CPU. The timing test shifts that output by half a second and applies the known offset. It measures alignment only. A separate regression test rejects unrelated same-language text even with perfect time coverage. No external translation service or diarization model was available in this test.

## Review and recovery

Each input becomes a new queued run with a SHA-256 digest. A worker claims the run with an expiring lease and renews it during processing. The database rejects results from stale workers. Temporary failures have a three-attempt budget. Invalid input is retained for diagnosis. SQLite WAL is intended for one host.

The reviewer records a reason for acceptance or hold. Open exceptions and held rows prevent approval. Revision checks reject stale decisions. Reopen an approval to review it again. Replaying a prior input creates a linked run with an independent review history. It does not reverse external transactions. CSV files and domain artifacts are draft exports, accessible before approval. Uploaded inputs remain on local disk until the operator removes the workspace.

## Automation

Open /docs for OpenAPI. Send the X-Workspace header with value 1 on API writes. Use POST /api/jobs for a JSON document, GET /api/jobs/{key} for status and evidence, and POST /api/jobs/{key}/review for decisions. The CLI accepts `python app.py import path.json`, `list`, `show ID` and `worker`.

To use MCP over stdio set the working directory to workbench, use the virtual environment Python executable and arguments `app.py mcp`. The local process inherits access to the workspace. Use only trusted clients. It supports example, history, findings, compare_runs and inspect_data. The last tool executes domain analysis in memory. It never approves a run. The [MCP test](workbench/test_mcp.py) opens a real client session and exercises the tools.

## Deployment boundaries

Run this as a private local service. Expose only the loopback endpoint and use a trusted SSH tunnel for remote access. Do not put shared credentials on a public listener. Keep real identity data, financial records, keys, uploaded media, runtime databases and model weights out of version control. The worker stores original inputs and review notes. Use fictional records for demonstrations. The MCP process reads the same workspace as the API and must be run under a trusted OS account.

## Verification record

```json
{
  "source": "John F. Kennedy inaugural address (1961), 11-second jfk.flac test excerpt",
  "sha256": "63a4b1e4c1dc655ac70961ffbf518acd249df237e5a0152faae9a4a836949715",
  "model": "faster-whisper tiny.en CPU int8",
  "elapsed_seconds": 1.44,
  "duration": 11.0,
  "segments": 4,
  "notes": "A controlled 500 ms delay applied to the ASR output. Timing comparison is not a transcription quality estimate.",
  "shifted": {
    "Cues": 4,
    "Timing coverage": "92.2%",
    "Review": 1,
    "Duration": "00:00:11.000"
  },
  "aligned": {
    "Cues": 4,
    "Timing coverage": "100.0%",
    "Review": 0,
    "Duration": "00:00:10.500"
  }
}
```

Independent work sample by Dhia Eddine Mahdaoui. No access to an employer’s internal systems.
