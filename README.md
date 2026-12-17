# Real-Time Voice AI Agent

Talk to a Gemini-powered agent in the browser. Built with Python, Google ADK, Gemini Live API and WebSockets.

## Run it
Needs Python 3.10+, Chrome or Edge, and a free API key from https://aistudio.google.com/apikey

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env  (then add your key)
uvicorn app.main:app --reload
```
Open http://localhost:8000, click **Start talking** and allow the microphone.

## How it works
```mermaid
flowchart LR
    B[Browser<br>mic and speaker] <-->|WebSocket, PCM audio| F[FastAPI server]
    F <-->|LiveRequestQueue / run_live| A[Google ADK agent]
    A <-->|bidirectional stream| G[Gemini Live API]
```
The browser sends 16 kHz audio and plays back 24 kHz audio.

- **Async handling:** one task sends audio up, another reads model events; either ending cleans up both.
- **Interruption:** Gemini detects speech and ADK emits `interrupted`; the browser drops queued audio.
- **Sessions:** each page load has a session id, so Stop/Start keeps the conversation. History is in memory and is lost on server restart.

## Files
- `app/agent.py` - agent, prompt and time tool
- `app/main.py` - server and WebSocket bridge
- `static/` - web page, audio capture and playback

## Credit
Learned from the live-dj tutorial: https://github.com/cuppibla/live-dj

## Limits
Runs locally for one trusted user: there is no login or rate limiting. Use headphones if the agent interrupts itself.
