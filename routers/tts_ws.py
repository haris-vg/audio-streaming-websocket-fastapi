import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from utils.audio_mock import make_audio_chunk

router = APIRouter()


def _build_alignment(text: str) -> dict:
    chars = list(text)
    starts = [round(i * 0.05, 3) for i in range(len(chars))]
    ends = [round((i + 1) * 0.05, 3) for i in range(len(chars))]
    return {
        "characters": chars,
        "character_start_times_seconds": starts,
        "character_end_times_seconds": ends,
    }


@router.websocket("/v1/text-to-speech/{voice_id}/stream-input")
async def tts_stream(
    websocket: WebSocket,
    voice_id: str,
    model_id: str = Query(default="eleven_monolingual_v1"),
    output_format: str = Query(default="mp3_44100_128"),
) -> None:
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            text: str = msg.get("text", "")

            if text == "":
                # EOS — signal end of stream
                await websocket.send_text(json.dumps({"audio": None, "isFinal": True}))
                await websocket.close()
                return

            if text.strip() == "":
                # BOS (single space) — acknowledge and wait for real text
                continue

            # Text chunk — respond with a mock audio chunk + alignment
            alignment = _build_alignment(text)
            response = {
                "audio": make_audio_chunk(duration_ms=200),
                "isFinal": False,
                "alignment": alignment,
                "normalizedAlignment": alignment,
            }
            await websocket.send_text(json.dumps(response))

    except WebSocketDisconnect:
        pass
