import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from utils.transcript_mock import MockTranscriptGenerator

router = APIRouter()


@router.websocket("/v1/speech-to-text/realtime")
async def stt_realtime(
    websocket: WebSocket,
    model_id: str = Query(default="scribe_v2_realtime"),
    language_code: str = Query(default="en"),
    include_timestamps: bool = Query(default=False),
) -> None:
    await websocket.accept()
    generator = MockTranscriptGenerator()

    # Confirm session — same as real ElevenLabs
    await websocket.send_text(json.dumps(generator.session_started(model_id, language_code)))

    async def _send_messages(messages: list[dict]) -> None:
        for msg in messages:
            await websocket.send_text(json.dumps(msg))

    try:
        while True:
            data = await websocket.receive()

            if data.get("bytes"):
                # Binary PCM frame — treat as audio chunk
                await _send_messages(generator.on_audio_chunk(language_code))
                continue

            text = data.get("text")
            if not text:
                continue

            msg = json.loads(text)
            msg_type = msg.get("message_type")

            if msg_type == "input_audio_chunk":
                # JSON audio frame (base64 PCM)
                await _send_messages(generator.on_audio_chunk(language_code))

            elif msg_type == "commit":
                # Client signals end of an utterance
                await _send_messages(generator.on_commit(language_code))

    except WebSocketDisconnect:
        pass
