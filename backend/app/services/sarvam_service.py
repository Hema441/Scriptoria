import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SARVAM_TRANSLATE_URL = "https://api.sarvam.ai/translate"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"

MAX_TRANSLATE_CHARS = 1000
MAX_TTS_CHARS = 2500

SUPPORTED_BULBUL_V4_SPEAKERS = {
    "kavitha_te_narration",
    "tarun_te_narration",
    "kavitha_te_conversation",
    "pooja_te_conversation",
}
DEFAULT_BULBUL_V4_SPEAKER = "kavitha_te_narration"

SARVAM_SUPPORTED_LANGUAGES = {
    "English": "en-IN",
    "Telugu": "te-IN",
    "Hindi": "hi-IN",
    "Tamil": "ta-IN",
    "Kannada": "kn-IN",
    "Malayalam": "ml-IN",
    "Bengali": "bn-IN",
    "Marathi": "mr-IN",
}
ALL_12_LANGUAGES = [
    "English",
    "Telugu",
    "Hindi",
    "Tamil",
    "Kannada",
    "Malayalam",
    "Bengali",
    "Marathi",
    "Spanish",
    "French",
    "Arabic",
    "Japanese",
]


class SarvamServiceError(Exception):
    """Base error for Sarvam AI translation and TTS operations."""


class SarvamConfigurationError(SarvamServiceError):
    """Raised when SARVAM_API_KEY is missing or unconfigured."""


class SarvamValidationError(SarvamServiceError):
    """Raised when caller input fails validation."""


class SarvamUpstreamError(SarvamServiceError):
    """Raised when Sarvam AI returns an HTTP or network error."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _post_sarvam_json(url: str, api_key: str, payload: dict, timeout: int = 45) -> dict:
    if not api_key or not api_key.strip():
        raise SarvamConfigurationError(
            "Sarvam AI is not configured on the server. Please set SARVAM_API_KEY in backend/.env."
        )

    body = json.dumps(payload).encode("utf-8")
    req = Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "api-subscription-key": api_key.strip(),
        },
        method="POST",
    )

    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw)
    except HTTPError as exc:
        status = exc.code or 502
        if status in (401, 403):
            raise SarvamUpstreamError(
                "Sarvam AI authentication failed. Please check SARVAM_API_KEY on the server.",
                status_code=502,
            ) from exc
        if status == 429:
            raise SarvamUpstreamError(
                "Sarvam AI rate limit or credit limit reached. Please try again later.",
                status_code=429,
            ) from exc
        if 400 <= status < 500:
            raise SarvamUpstreamError(
                "Sarvam AI rejected the translation or speech request.",
                status_code=400,
            ) from exc
        raise SarvamUpstreamError(
            "Sarvam AI service is temporarily unavailable. Please try again shortly.",
            status_code=502,
        ) from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise SarvamUpstreamError(
            "Unable to reach Sarvam AI service right now. Please try again shortly.",
            status_code=502,
        ) from exc


def translate_english_to_telugu(
    api_key: str,
    text: str,
    *,
    model: str = "mayura:v1",
    max_chars: int = MAX_TRANSLATE_CHARS,
) -> str:
    """Translate an English chunk (<= 1,000 chars) to natural colloquial Telugu."""
    clean_text = (text or "").strip()
    if not clean_text:
        raise SarvamValidationError("Text chunk is required for Telugu translation.")
    if len(clean_text) > max_chars:
        raise SarvamValidationError(
            f"Text chunk exceeds the {max_chars}-character translation limit."
        )

    data = _post_sarvam_json(
        SARVAM_TRANSLATE_URL,
        api_key,
        {
            "input": clean_text,
            "source_language_code": "en-IN",
            "target_language_code": "te-IN",
            "model": model,
            "mode": "modern-colloquial",
            "output_script": "spoken-form-in-native",
        },
        timeout=30,
    )

    translated = (data.get("translated_text") or "").strip()
    if not translated:
        raise SarvamUpstreamError("Sarvam AI returned an empty Telugu translation.", status_code=502)
    return translated


def synthesize_speech_multilingual(
    api_key: str,
    text: str,
    *,
    language: str = "English",
    model: str = "bulbul:v4-flash",
    speaker: str = DEFAULT_BULBUL_V4_SPEAKER,
    pace: float = 1.0,
    max_chars: int = MAX_TTS_CHARS,
) -> dict:
    """Synthesize text in any Sarvam-supported language (8 of 12) into base64 MP3."""
    clean_lang = (language or "English").strip() or "English"
    lang_code = SARVAM_SUPPORTED_LANGUAGES.get(clean_lang)
    if not lang_code:
        raise SarvamValidationError(
            f"Sarvam AI TTS does not support {clean_lang}. Supported Sarvam languages: "
            + ", ".join(SARVAM_SUPPORTED_LANGUAGES.keys())
            + "."
        )

    clean_text = (text or "").strip()
    if not clean_text:
        raise SarvamValidationError("Text is required for speech synthesis.")
    if len(clean_text) > max_chars:
        raise SarvamValidationError(
            f"Text exceeds the {max_chars}-character TTS limit."
        )

    clean_speaker = (speaker or DEFAULT_BULBUL_V4_SPEAKER).strip()
    if clean_speaker not in SUPPORTED_BULBUL_V4_SPEAKERS:
        raise SarvamValidationError("Unsupported Bulbul v4 Flash speaker selected.")

    try:
        numeric_pace = float(pace)
    except (TypeError, ValueError) as exc:
        raise SarvamValidationError("Invalid speech speed value.") from exc
    if numeric_pace < 0.5 or numeric_pace > 2.0:
        raise SarvamValidationError("Speech speed must be between 0.5 and 2.0.")

    data = _post_sarvam_json(
        SARVAM_TTS_URL,
        api_key,
        {
            "text": clean_text,
            "language_code": lang_code,
            "model": model,
            "speaker": clean_speaker,
            "pace": round(numeric_pace, 2),
            "output_audio_codec": "mp3",
        },
        timeout=45,
    )

    audios = data.get("audios")
    if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
        raise SarvamUpstreamError("Sarvam AI returned no audio output.", status_code=502)

    return {
        "audioBase64": audios[0],
        "audioFormat": "mp3",
        "language": clean_lang,
        "languageCode": lang_code,
        "speaker": clean_speaker,
        "model": model,
    }


def synthesize_telugu_speech(
    api_key: str,
    telugu_text: str,
    *,
    model: str = "bulbul:v4-flash",
    speaker: str = DEFAULT_BULBUL_V4_SPEAKER,
    pace: float = 1.0,
    max_chars: int = MAX_TTS_CHARS,
) -> str:
    """Synthesize Telugu text (<= 2,500 chars) into base64-encoded MP3 audio via Bulbul v4 Flash."""
    clean_text = (telugu_text or "").strip()
    if not clean_text:
        raise SarvamValidationError("Telugu text is required for speech synthesis.")
    if len(clean_text) > max_chars:
        raise SarvamValidationError(
            f"Translated Telugu text exceeds the {max_chars}-character TTS limit."
        )

    clean_speaker = (speaker or DEFAULT_BULBUL_V4_SPEAKER).strip()
    if clean_speaker not in SUPPORTED_BULBUL_V4_SPEAKERS:
        raise SarvamValidationError(
            "Unsupported Bulbul v4 Flash speaker selected."
        )

    try:
        numeric_pace = float(pace)
    except (TypeError, ValueError) as exc:
        raise SarvamValidationError("Invalid speech speed value.") from exc

    if numeric_pace < 0.5 or numeric_pace > 2.0:
        raise SarvamValidationError("Speech speed must be between 0.5 and 2.0.")

    data = _post_sarvam_json(
        SARVAM_TTS_URL,
        api_key,
        {
            "text": clean_text,
            "language_code": "te-IN",
            "model": model,
            "speaker": clean_speaker,
            "pace": round(numeric_pace, 2),
            "output_audio_codec": "mp3",
        },
        timeout=45,
    )

    audios = data.get("audios")
    if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
        raise SarvamUpstreamError("Sarvam AI returned no audio output.", status_code=502)
    return audios[0]


def narrate_english_chunk_in_telugu(
    api_key: str,
    english_text: str,
    *,
    speaker: str = DEFAULT_BULBUL_V4_SPEAKER,
    pace: float = 1.0,
    translate_model: str = "mayura:v1",
    tts_model: str = "bulbul:v4-flash",
    translate_max_chars: int = MAX_TRANSLATE_CHARS,
    tts_max_chars: int = MAX_TTS_CHARS,
) -> dict:
    """Translate an English story chunk to Telugu and synthesize MP3 audio."""
    clean_speaker = (speaker or DEFAULT_BULBUL_V4_SPEAKER).strip()
    if clean_speaker not in SUPPORTED_BULBUL_V4_SPEAKERS:
        raise SarvamValidationError("Unsupported Bulbul v4 Flash speaker selected.")
    try:
        numeric_pace = float(pace)
    except (TypeError, ValueError) as exc:
        raise SarvamValidationError("Invalid speech speed value.") from exc
    if numeric_pace < 0.5 or numeric_pace > 2.0:
        raise SarvamValidationError("Speech speed must be between 0.5 and 2.0.")

    translated_text = translate_english_to_telugu(
        api_key,
        english_text,
        model=translate_model,
        max_chars=translate_max_chars,
    )

    # Guard against rare expansion beyond Bulbul's 2,500-char limit
    if len(translated_text) > tts_max_chars:
        translated_text = translated_text[:tts_max_chars]

    audio_base64 = synthesize_telugu_speech(
        api_key,
        translated_text,
        model=tts_model,
        speaker=speaker,
        pace=pace,
        max_chars=tts_max_chars,
    )

    return {
        "translatedText": translated_text,
        "audioBase64": audio_base64,
        "audioMimeType": "audio/mpeg",
        "languageCode": "te-IN",
        "speaker": clean_speaker,
        "pace": round(float(pace), 2),
    }
