import asyncio
import json
import os

import websockets
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

router = APIRouter()
_EL_TTS_BASE = "wss://api.elevenlabs.io/v1/text-to-speech"


@router.websocket("/elevenlabs/v1/text-to-speech/{voice_id}/stream-input")
async def tts_elevenlabs_proxy(
    websocket: WebSocket,
    voice_id: str,
    model_id: str = Query(default="eleven_monolingual_v1"),
    output_format: str = Query(default="mp3_44100_128"),
) -> None:
    api_key = os.getenv("ELEVENLABS_API_KEY", "")
    await websocket.accept()

    if not api_key or api_key == "your_key_here":
        await websocket.send_text(json.dumps({"error": "ELEVENLABS_API_KEY not set in .env"}))
        await websocket.close()
        return

    el_url = (
        f"{_EL_TTS_BASE}/{voice_id}/stream-input"
        f"?model_id={model_id}&output_format={output_format}"
    )

    try:
        async with websockets.connect(el_url, additional_headers={"xi-api-key": api_key}) as el_ws:
            async def _from_client() -> None:
                try:
                    while True:
                        data = await websocket.receive_text()
                        await el_ws.send(data)
                except (WebSocketDisconnect, Exception):
                    pass

            async def _from_elevenlabs() -> None:
                try:
                    async for msg in el_ws:
                        if isinstance(msg, str):
                            await websocket.send_text(msg)
                        else:
                            await websocket.send_bytes(msg)
                except Exception:
                    pass

            await asyncio.gather(_from_client(), _from_elevenlabs())
    except Exception as exc:
        try:
            await websocket.send_text(json.dumps({"error": str(exc)}))
            await websocket.close()
        except Exception:
            pass
