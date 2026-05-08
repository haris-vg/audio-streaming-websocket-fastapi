from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.responses import FileResponse
from routers import basic_ws, tts_ws, stt_ws, tts_elevenlabs_ws, stt_elevenlabs_ws

_TEMPLATES = Path(__file__).parent / "templates"

app = FastAPI(title="ElevenLabs WebSocket Mimic", version="0.1.0")

app.include_router(basic_ws.router)
app.include_router(tts_ws.router)
app.include_router(stt_ws.router)
app.include_router(tts_elevenlabs_ws.router)
app.include_router(stt_elevenlabs_ws.router)


@app.get("/", include_in_schema=False)
async def ui() -> FileResponse:
    return FileResponse(_TEMPLATES / "index.html")
