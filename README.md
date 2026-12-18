# Speaker-labelled transcription in FastAPI with AudioPod

A FastAPI endpoint that takes an uploaded interview, podcast or meeting recording and returns a transcript that says who spoke when, using the [AudioPod](https://audiopod.ai) Python SDK (`pip install audiopod`).

## Quickstart

```bash
pip install -r requirements.txt
export AUDIOPOD_API_KEY=ap_...          # create one at https://audiopod.ai/dashboard/account/api-keys
uvicorn main:app
curl -F file=@interview.mp3 http://localhost:8000/transcribe
# -> {"job_id": 123, "speakers": ["SPEAKER_00", "SPEAKER_01"], "segments": [...]}
```

Expected output (shortened):

```json
{
  "job_id": 123,
  "speakers": ["SPEAKER_00", "SPEAKER_01"],
  "segments": [
    {"speaker": "SPEAKER_00", "start": 0.0, "end": 4.2, "text": "Thanks for joining me today. Can you tell us how you started the company?"},
    {"speaker": "SPEAKER_01", "start": 4.9, "end": 8.6, "text": "Sure. We started in a garage with two laptops and a lot of coffee."}
  ]
}
```

Pass a language to skip auto-detection: `curl -F file=@interview.mp3 -F language=en ...`. Interactive docs are at http://localhost:8000/docs.

## How it works

All of the AudioPod code is in [`main.py`](main.py):

```python
from audiopod import Client

client = Client()  # reads AUDIOPOD_API_KEY

job = client.transcription.transcribe(
    audio_file="interview.mp3",
    speaker_diarization=True,   # label each segment with its speaker
    wait_for_completion=True,   # poll until the job is COMPLETED
)
transcript = client.transcription.get_transcript(job["id"], format="json")
for seg in transcript["segments"]:
    print(seg["speaker_label"], seg["start"], seg["text"])
```

- `transcribe(...)` uploads the file and, with `wait_for_completion=True`, blocks until the job finishes, so the endpoint runs it in a thread pool to keep the event loop free.
- `get_transcript(job_id, format=...)` also takes `"txt"`, `"srt"` and `"vtt"` for plain text and subtitles.
- To transcribe a file that is already online, pass `url="https://..."` in place of `audio_file`.

## Pricing

The free plan includes 1,000 credits a month with no card. Paid plans start at $20 a month, or pay as you go from $5 with no subscription. See [pricing](https://go2.gg/ap-ex-pricing).

## Links

- AudioPod: https://audiopod.ai
- Docs: https://docs.audiopod.ai (transcription guide: https://docs.audiopod.ai/quickstarts/transcription)
- Python SDK: https://pypi.org/project/audiopod/

## License

MIT
