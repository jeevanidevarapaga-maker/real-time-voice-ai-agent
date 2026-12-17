import asyncio
import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # must run before the agent reads its settings

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google.adk.agents import LiveRequestQueue
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agent import root_agent

APP_NAME = "voice-agent"
STATIC = Path(__file__).parent.parent / "static"

logger = logging.getLogger(APP_NAME)
app = FastAPI()
app.mount("/static", StaticFiles(directory=STATIC), name="static")
sessions = InMemorySessionService()
runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=sessions)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


async def upstream(ws: WebSocket, queue: LiveRequestQueue):
    """Browser -> model: forward raw 16 kHz PCM microphone chunks."""
    while True:
        chunk = await ws.receive_bytes()
        queue.send_realtime(types.Blob(data=chunk, mime_type="audio/pcm;rate=16000"))


async def downstream(ws: WebSocket, events):
    """Model -> browser: audio as binary frames, everything else as JSON."""
    async for event in events:
        if event.error_code:
            await ws.send_json({"type": "error", "message": event.error_message or event.error_code})
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.inline_data and part.inline_data.mime_type.startswith("audio/pcm"):
                    await ws.send_bytes(part.inline_data.data)
        for role, t in (("user", event.input_transcription), ("agent", event.output_transcription)):
            if t and t.text:
                await ws.send_json({"type": "transcript", "role": role,
                                    "text": t.text, "partial": bool(event.partial)})
        if event.interrupted:
            await ws.send_json({"type": "interrupted"})
        if event.turn_complete:
            await ws.send_json({"type": "turn_complete"})


@app.websocket("/ws/{session_id}")
async def voice(ws: WebSocket, session_id: str):
    await ws.accept()
    ids = {"app_name": APP_NAME, "user_id": "local", "session_id": session_id}
    if not await sessions.get_session(**ids):  # reuse history on reconnect
        await sessions.create_session(**ids)

    queue = LiveRequestQueue()
    config = RunConfig(
        streaming_mode=StreamingMode.BIDI,
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                voice_name=os.getenv("LIVE_VOICE", "Aoede")))),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=types.SessionResumptionConfig(),
    )
    events = runner.run_live(user_id="local", session_id=session_id,
                             live_request_queue=queue, run_config=config)
    tasks = [asyncio.create_task(upstream(ws, queue)),
             asyncio.create_task(downstream(ws, events))]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()  # surface any exception
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.exception("Live session failed")
        try:
            await ws.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        queue.close()
        try:
            await ws.close()
        except Exception:
            pass
