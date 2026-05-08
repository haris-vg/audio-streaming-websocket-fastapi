import asyncio
import base64
import json
import os

import websockets
import websockets.exceptions
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

router = APIRouter()
_EL_STT_BASE = "wss://api.elevenlabs.io/v1/speech-to-text"


@router.websocket("/elevenlabs/v1/speech-to-text/realtime")
async def stt_elevenlabs_proxy(
    websocket: WebSocket,
    model_id: str = Query(default="scribe_v2_realtime"),
    language_code: str = Query(default="en"),
) -> None:
    api_key = os.getenv("ELEVENLABS_API_KEY", "")
    await websocket.accept()

    if not api_key or api_key == "your_key_here":
        await websocket.send_text(json.dumps({"error": "ELEVENLABS_API_KEY not set in .env"}))
        await websocket.close()
        return

    # audio_format=pcm_16000 matches what the browser sends (PCM16 @ 16 kHz)
    # vad commit_strategy: ElevenLabs auto-detects utterances — no manual commit needed
    el_url = (
        f"{_EL_STT_BASE}/realtime"
        f"?model_id={model_id}&language_code={language_code}"
        f"&audio_format=pcm_16000&commit_strategy=vad"
    )

    try:
        async with websockets.connect(el_url, additional_headers={"xi-api-key": api_key}) as el_ws:
            async def _from_client() -> None:
                try:
                    while True:
                        data = await websocket.receive()
                        if data.get("bytes"):
                            # ElevenLabs STT expects JSON with base64 audio, not raw binary
                            b64 = base64.b64encode(data["bytes"]).decode("utf-8")
                            await el_ws.send(json.dumps({
                                "message_type": "input_audio_chunk",
                                "audio_base_64": b64,
                            }))
                        elif data.get("text"):
                            # JSON messages (commit, etc.) pass through as-is
                            await el_ws.send(data["text"])
                except (WebSocketDisconnect, Exception):
                    pass

            async def _from_elevenlabs() -> None:
                try:
                    async for msg in el_ws:
                        if isinstance(msg, str):
                            await websocket.send_text(msg)
                        else:
                            await websocket.send_bytes(msg)
                except websockets.exceptions.ConnectionClosedError as exc:
                    try:
                        await websocket.send_text(json.dumps({
                            "type": "error",
                            "message": f"ElevenLabs closed: {exc.code} {exc.reason}",
                        }))
                    except Exception:
                        pass
                except Exception as exc:
                    try:
                        await websocket.send_text(json.dumps({"type": "error", "message": str(exc)}))
                    except Exception:
                        pass

            await asyncio.gather(_from_client(), _from_elevenlabs())
    except Exception as exc:
        try:
            await websocket.send_text(json.dumps({"error": str(exc)}))
            await websocket.close()
        except Exception:
            pass
