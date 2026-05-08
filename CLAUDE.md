# audio-streaming-websocket-fastapi

A FastAPI learning project that implements and mimics ElevenLabs' WebSocket API formats for Text-to-Speech streaming and Speech-to-Text realtime transcription.

## Purpose

Understand real-time WebSocket protocol design by:
- Reproducing ElevenLabs' exact message schemas with mock data (no API key)
- Proxying to the real ElevenLabs API (API key required)
- Comparing both side-by-side in an interactive HTML UI

## How to run

```bash
uv sync
uv run uvicorn main:app --reload
```

Server at `http://localhost:8000`. UI at `/`, Swagger at `/docs`.

## Project structure

```
main.py                         # App factory — loads .env, mounts all routers, serves /
routers/
  basic_ws.py                   # Echo WS at /ws
  tts_ws.py                     # Mock TTS at /v1/text-to-speech/{voice_id}/stream-input
  stt_ws.py                     # Mock STT at /v1/speech-to-text/realtime
  tts_elevenlabs_ws.py          # Real TTS proxy at /elevenlabs/v1/text-to-speech/...
  stt_elevenlabs_ws.py          # Real STT proxy at /elevenlabs/v1/speech-to-text/realtime
utils/
  audio_mock.py                 # Silent WAV generator — struct only, no audio libs
  transcript_mock.py            # MockTranscriptGenerator — stateful per-connection class
templates/
  index.html                    # Single-page UI: Echo, Mock TTS, Mock STT, Real TTS, Real STT
.env                            # ELEVENLABS_API_KEY (gitignored)
.env.example                    # Template
```

## Key protocol facts learned from ElevenLabs

### Both client and server use `message_type` (not `type`)
ElevenLabs STT uses `message_type` for **all** messages in both directions:
- Client sends: `{"message_type": "input_audio_chunk", "audio_base_64": "..."}`
- Server sends: `{"message_type": "session_started"}`, `{"message_type": "partial_transcript", "text": "..."}`, `{"message_type": "committed_transcript", "text": "..."}`

### TTS auth — HTTP header, not URL param
`xi-api-key` must be sent as an HTTP header on the WebSocket upgrade request.
With `websockets==16.0`: `websockets.connect(url, additional_headers={"xi-api-key": api_key})`

### STT audio format — JSON base64, not raw binary
The browser sends raw PCM16 binary frames. ElevenLabs STT does **not** accept binary frames directly — it expects:
```json
{"message_type": "input_audio_chunk", "audio_base_64": "<base64_pcm16>"}
```
The STT proxy (`stt_elevenlabs_ws.py`) converts binary → base64 JSON before forwarding.

### STT commit strategy — VAD, not manual
Real ElevenLabs STT uses `commit_strategy=vad` (Voice Activity Detection). The server auto-commits on silence and produces `committed_transcript`. There is no standalone commit message for real ElevenLabs — only the mock supports `{"message_type": "commit"}`.

### STT model — `scribe_v2_realtime` only
`scribe_v2_realtime` is the only supported model for ElevenLabs realtime STT.

### Browser WS messages may be binary even when JSON
ElevenLabs can send JSON server→client over binary WebSocket frames (not text frames). The HTML UI uses `parseMsg()` to handle `Blob`, `ArrayBuffer`, and `string` before calling `JSON.parse`.

## Key design notes

- `utils/audio_mock.py` builds a valid WAV header with `struct.pack` — no third-party audio library.
- `routers/stt_ws.py` uses `websocket.receive()` (Starlette low-level) to handle both binary PCM and JSON text frames in one loop.
- `MockTranscriptGenerator` is instantiated per-connection — maintains chunk count and phrase index as instance state.
- TTS alignment uses uniform 50ms/character timing (mock approximation of ElevenLabs phoneme timing).
- Both real proxies use `asyncio.gather()` with two coroutines to forward messages concurrently in both directions.
- Errors from ElevenLabs are forwarded to the browser as `{"type": "error", "message": "..."}` — not silently swallowed.