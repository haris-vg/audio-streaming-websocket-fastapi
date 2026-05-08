# audio-streaming-websocket-fastapi

A FastAPI server with two layers:

1. **Mock endpoints** — reproduce ElevenLabs' exact WebSocket message format with generated audio/transcripts. No API key needed.
2. **ElevenLabs proxy endpoints** — relay WebSocket connections to the real ElevenLabs API. API key stays server-side.
3. **HTML UI** at `http://localhost:8000` to test all five endpoints interactively.

---

## Setup

```bash
cp .env.example .env
# Edit .env — set ELEVENLABS_API_KEY=your_key_here

uv sync
uv run uvicorn main:app --reload
```

Open `http://localhost:8000` for the interactive UI, or `http://localhost:8000/docs` for Swagger.

---

## Endpoints

| Type | Path | Mode | Description |
|------|------|------|-------------|
| WS | `/ws` | mock | Basic echo |
| WS | `/v1/text-to-speech/{voice_id}/stream-input` | mock | TTS stream — silent WAV in ElevenLabs format |
| WS | `/v1/speech-to-text/realtime` | mock | STT realtime — fake transcripts in ElevenLabs format |
| WS | `/elevenlabs/v1/text-to-speech/{voice_id}/stream-input` | **real** | Proxies to ElevenLabs TTS |
| WS | `/elevenlabs/v1/speech-to-text/realtime` | **real** | Proxies to ElevenLabs STT |
| GET | `/` | — | HTML test UI |
| GET | `/docs` | — | Swagger UI |

---

## TTS WebSocket Protocol

Both the mock and real proxy use the **same message format** (ElevenLabs standard).

### Connect

```
ws://localhost:8000/v1/text-to-speech/{voice_id}/stream-input?model_id=eleven_monolingual_v1
ws://localhost:8000/elevenlabs/v1/text-to-speech/{voice_id}/stream-input?model_id=eleven_monolingual_v1
```

### Query parameters

| Param | Default | Description |
|-------|---------|-------------|
| `model_id` | `eleven_monolingual_v1` | TTS model |
| `output_format` | `mp3_44100_128` | Audio format |

### Client → Server

**1. BOS (beginning of stream)**
```json
{
  "text": " ",
  "voice_settings": { "stability": 0.5, "similarity_boost": 0.8 },
  "xi_api_key": "YOUR_KEY",
  "generation_config": { "chunk_length_schedule": [120] }
}
```

**2. Text chunks** (one or more)
```json
{ "text": "Hello world. " }
```

**3. EOS — empty string signals end of stream**
```json
{ "text": "" }
```

### Server → Client

**Audio chunk** (one per text chunk received)
```json
{
  "audio": "<base64_encoded_audio>",
  "isFinal": false,
  "alignment": {
    "characters": ["H","e","l","l","o"],
    "character_start_times_seconds": [0.0, 0.05, 0.1, 0.15, 0.2],
    "character_end_times_seconds":   [0.05, 0.1, 0.15, 0.2, 0.25]
  },
  "normalizedAlignment": { "...same structure..." }
}
```

**Final message** (after EOS — server closes connection)
```json
{ "audio": null, "isFinal": true }
```

> Mock returns silent WAV chunks. Real ElevenLabs returns MP3 stream chunks.

---

## STT WebSocket Protocol

> **Key discovery:** ElevenLabs uses `message_type` (not `type`) for **both** client→server and server→client messages.

### Connect

```
ws://localhost:8000/v1/speech-to-text/realtime?model_id=scribe_v2_realtime
ws://localhost:8000/elevenlabs/v1/speech-to-text/realtime?model_id=scribe_v2_realtime
```

> `scribe_v2_realtime` is the only supported model for ElevenLabs realtime STT.

### Query parameters

| Param | Default | Description |
|-------|---------|-------------|
| `model_id` | `scribe_v2_realtime` | Must be `scribe_v2_realtime` |
| `language_code` | `en` | ISO 639-1 or 639-3 code |
| `include_timestamps` | `false` | Word-level timestamps in committed transcripts |

> The real proxy also adds `commit_strategy=vad` and `audio_format=pcm_16000` automatically.

### Authentication (real proxy only)

The API key is sent in the `xi-api-key` **HTTP header** on the WebSocket upgrade request. The proxy adds this header server-side from `ELEVENLABS_API_KEY` in `.env` — the key never reaches the browser.

### Client → Server

**Binary frame** — raw PCM16, 16 kHz, mono  
_(The real proxy converts binary frames to base64 JSON before forwarding to ElevenLabs.)_

**JSON audio chunk**
```json
{ "message_type": "input_audio_chunk", "audio_base_64": "<base64_pcm16_16khz>" }
```

**Commit** _(mock only — forces a final transcript immediately)_
```json
{ "message_type": "commit" }
```

> For real ElevenLabs, `commit_strategy=vad` is used — the server auto-detects utterances and there is no standalone commit message.

### Server → Client

All server messages use the `message_type` field (same key as client messages).

**Session started** — sent immediately on connect
```json
{
  "message_type": "session_started",
  "transcription_config": {
    "model_id": "scribe_v2_realtime",
    "language_code": "en",
    "audio_format": "pcm_16000"
  }
}
```

**Partial transcript** — live in-progress update
```json
{ "message_type": "partial_transcript", "text": "Hello", "language_code": "en", "speaker_id": "0" }
```

**Committed transcript** — final, stable transcript of an utterance
```json
{ "message_type": "committed_transcript", "text": "Hello world.", "language_code": "en", "speaker_id": "0" }
```

---

## Testing with wscat

```bash
npm install -g wscat
```

**Echo**
```bash
wscat -c ws://localhost:8000/ws
# type anything -> echoes back
```

**Mock TTS**
```bash
wscat -c "ws://localhost:8000/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM/stream-input?model_id=eleven_monolingual_v1"
# send: {"text": " ", "voice_settings": {"stability": 0.5, "similarity_boost": 0.8}}
# send: {"text": "Hello world. "}
# send: {"text": ""}
# <- {"audio": "<base64>", "isFinal": false, "alignment": {...}}
# <- {"audio": null, "isFinal": true}
```

**Mock STT**
```bash
wscat -c "ws://localhost:8000/v1/speech-to-text/realtime?model_id=scribe_v2_realtime"
# <- {"message_type": "session_started", ...}
# send: {"message_type": "input_audio_chunk", "audio_base_64": "AAAA"}
# <- {"message_type": "partial_transcript", "text": "Hello"}
# send: {"message_type": "input_audio_chunk", "audio_base_64": "AAAA"}
# send: {"message_type": "input_audio_chunk", "audio_base_64": "AAAA"}
# <- {"message_type": "committed_transcript", "text": "Hello world."}
# send: {"message_type": "commit"}   <- mock only, forces flush
```

---

## Architecture

```
Browser / wscat
     |
     | WebSocket
     v
FastAPI (this server)
  ├─ /ws                               → echo (routers/basic_ws.py)
  ├─ /v1/text-to-speech/...            → mock WAV + alignment (routers/tts_ws.py)
  ├─ /v1/speech-to-text/realtime       → mock transcripts (routers/stt_ws.py)
  ├─ /elevenlabs/v1/text-to-speech/... → proxy (routers/tts_elevenlabs_ws.py)
  │                                           |  xi-api-key header (server-side)
  │                                           v
  │                               wss://api.elevenlabs.io/v1/text-to-speech/...
  └─ /elevenlabs/v1/speech-to-text/... → proxy (routers/stt_elevenlabs_ws.py)
                                                |  binary → base64 JSON conversion
                                                |  commit_strategy=vad
                                                v
                                    wss://api.elevenlabs.io/v1/speech-to-text/realtime
```

### Mock audio (`utils/audio_mock.py`)
Generates a valid silent WAV file using Python's `struct` module — no audio libraries needed. Returns it base64-encoded to match ElevenLabs' TTS response format.

### Mock transcripts (`utils/transcript_mock.py`)
`MockTranscriptGenerator` is a per-connection stateful class. Sends `partial_transcript` after the 1st audio chunk, `committed_transcript` after the 3rd, cycling through predefined phrases. All messages use `message_type` to exactly match real ElevenLabs.

### Real TTS proxy (`routers/tts_elevenlabs_ws.py`)
Connects to ElevenLabs via `websockets.connect()` with `additional_headers={"xi-api-key": api_key}`. Two concurrent `asyncio` tasks forward messages in both directions. Client sends JSON text; ElevenLabs sends JSON audio chunks.

### Real STT proxy (`routers/stt_elevenlabs_ws.py`)
Same bidirectional proxy pattern. Key difference: the browser sends raw binary PCM16 frames, but ElevenLabs STT expects `{"message_type": "input_audio_chunk", "audio_base_64": "..."}` JSON. The proxy converts binary → base64 JSON before forwarding. Uses `commit_strategy=vad` so ElevenLabs auto-commits on silence — no manual commit message needed.
