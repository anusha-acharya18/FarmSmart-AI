SUPPORTED_LANGUAGES = {
    "English": "en-IN",
    "Kannada": "kn-IN",
    "Hindi": "hi-IN",
    "Tamil": "ta-IN",
    "Telugu": "te-IN",
    "Malayalam": "ml-IN"
}


def get_supported_languages():
    return SUPPORTED_LANGUAGES.copy()


def process_voice_text(transcribed_text, language="English"):
    """Process speech text received from the frontend."""

    if not isinstance(transcribed_text, str) or not transcribed_text.strip():
        return {
            "status": "error",
            "message": "No speech text was received."
        }

    if language not in SUPPORTED_LANGUAGES:
        return {
            "status": "error",
            "message": "Selected language is not supported."
        }

    return {
        "status": "success",
        "recognized_text": transcribed_text.strip(),
        "language": language,
        "language_code": SUPPORTED_LANGUAGES[language],
        "message": "Voice input received successfully."
    }


def prepare_voice_response(message, language="English"):
    """Prepare text for browser text-to-speech."""

    if not isinstance(message, str) or not message.strip():
        return {
            "status": "error",
            "message": "Response text cannot be empty."
        }

    if language not in SUPPORTED_LANGUAGES:
        return {
            "status": "error",
            "message": "Selected language is not supported."
        }

    return {
        "status": "success",
        "text": message.strip(),
        "language": language,
        "language_code": SUPPORTED_LANGUAGES[language]
    }