"""Speaker-labelled transcription in FastAPI with AudioPod.

POST an interview recording to /transcribe and get back who said what, with
timestamps:

    pip install -r requirements.txt
    export AUDIOPOD_API_KEY=ap_...
    uvicorn main:app
    curl -F file=@interview.mp3 http://localhost:8000/transcribe
"""

import os
import shutil
import tempfile
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from audiopod import Client
from audiopod.exceptions import AudioPodError, InsufficientBalanceError

app = FastAPI(title="Speaker-labelled transcription with AudioPod")

# Reads AUDIOPOD_API_KEY from the environment. The generous request timeout
# leaves room to upload a long interview.
client = Client(timeout=300)


class Segment(BaseModel):
    speaker: str
    start: float
    end: float
    text: str


class Transcript(BaseModel):
    job_id: int
    speakers: List[str]
    segments: List[Segment]


def transcribe_file(path: str, language: Optional[str]) -> Transcript:
    # Uploads the file, then polls until the job is COMPLETED (or raises).
    job = client.transcription.transcribe(
        audio_file=path,
        language=language,
        speaker_diarization=True,
        wait_for_completion=True,
        timeout=1800,
    )
    data = client.transcription.get_transcript(job["id"], format="json")

    segments = [
        Segment(
            speaker=seg.get("speaker_label") or "SPEAKER_00",
            start=float(seg.get("start") or 0.0),
            end=float(seg.get("end") or 0.0),
            text=(seg.get("text") or "").strip(),
        )
        for seg in data.get("segments", [])
    ]
    speakers = sorted({seg.speaker for seg in segments})
    return Transcript(job_id=job["id"], speakers=speakers, segments=segments)


@app.post("/transcribe", response_model=Transcript)
async def transcribe(
    file: UploadFile = File(..., description="Audio or video of the interview"),
    language: Optional[str] = Form(None, description="ISO 639-1 code; detected when omitted"),
) -> Transcript:
    suffix = os.path.splitext(file.filename or "")[1] or ".mp3"
    with tempfile.TemporaryDirectory() as tmp:
        # Keep the original extension so the upload gets the right content type.
        path = os.path.join(tmp, f"upload{suffix}")
        with open(path, "wb") as out:
            shutil.copyfileobj(file.file, out)
        try:
            # The SDK call blocks while the job runs; keep it off the event loop.
            return await run_in_threadpool(transcribe_file, path, language)
        except InsufficientBalanceError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        except AudioPodError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except TimeoutError as exc:
            raise HTTPException(status_code=504, detail=str(exc)) from exc
        except Exception as exc:  # the SDK raises a bare Exception when a job fails
            raise HTTPException(status_code=502, detail=str(exc)) from exc
