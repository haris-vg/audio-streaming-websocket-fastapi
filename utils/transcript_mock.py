MOCK_PHRASES = [
    "Hello world.",
    "This is a test of the speech to text system.",
    "FastAPI makes building APIs simple and fast.",
    "WebSockets enable real-time bidirectional communication.",
    "The quick brown fox jumps over the lazy dog.",
]


class MockTranscriptGenerator:
    """Generates mock transcript events using the real ElevenLabs message_type schema."""

    def __init__(self) -> None:
        self._phrase_index = 0
        self._chunks_received = 0

    def _current_phrase(self) -> str:
        return MOCK_PHRASES[self._phrase_index % len(MOCK_PHRASES)]

    def _interim_text(self) -> str:
        words = self._current_phrase().split()
        return " ".join(words[: max(1, len(words) // 2)])

    def session_started(self, model_id: str, language_code: str) -> dict:
        return {
            "message_type": "session_started",
            "transcription_config": {
                "model_id": model_id,
                "language_code": language_code,
                "audio_format": "pcm_16000",
            },
        }

    def on_audio_chunk(self, language_code: str = "en") -> list[dict]:
        self._chunks_received += 1
        messages: list[dict] = []

        if self._chunks_received == 1:
            messages.append({
                "message_type": "partial_transcript",
                "text": self._interim_text(),
                "language_code": language_code,
                "speaker_id": "0",
            })
        elif self._chunks_received >= 3:
            messages.append({
                "message_type": "committed_transcript",
                "text": self._current_phrase(),
                "language_code": language_code,
                "speaker_id": "0",
            })
            self._phrase_index += 1
            self._chunks_received = 0

        return messages

    def on_commit(self, language_code: str = "en") -> list[dict]:
        result = [{
            "message_type": "committed_transcript",
            "text": self._current_phrase(),
            "language_code": language_code,
            "speaker_id": "0",
        }]
        self._phrase_index += 1
        self._chunks_received = 0
        return result
