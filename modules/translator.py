import os
import html
import requests

from flask import (
    Blueprint,
    render_template,
    request,
    session,
    redirect,
    url_for
)

translator_bp = Blueprint("translator", __name__)

# Google Cloud Translation API
GOOGLE_API_URL = (
    "https://translation.googleapis.com/language/translate/v2"
)

# MyMemory fallback API
MYMEMORY_API_URL = (
    "https://api.mymemory.translated.net/get"
)

# Read the API key from an environment variable.
GOOGLE_TRANSLATE_API_KEY = os.environ.get(
    "GOOGLE_TRANSLATE_API_KEY", ""
)

LANGUAGES = {
    "English": "en",
    "Kannada": "kn",
    "Hindi": "hi",
    "Tamil": "ta",
    "Telugu": "te",
    "Malayalam": "ml",
    "Marathi": "mr",
    "Gujarati": "gu",
    "Punjabi": "pa",
    "Bengali": "bn",
    "Urdu": "ur",
    "French": "fr",
    "German": "de",
    "Spanish": "es",
    "Arabic": "ar",
    "Japanese": "ja",
    "Chinese": "zh",
    "Portuguese": "pt",
    "Italian": "it",
    "Russian": "ru",
    "Turkish": "tr"
}

COMMON_KANNADA = {
    "farmer": "ರೈತ",
    "farm": "ಕೃಷಿ ಭೂಮಿ",
    "water": "ನೀರು",
    "rain": "ಮಳೆ",
    "soil": "ಮಣ್ಣು",
    "crop": "ಬೆಳೆ",
    "market": "ಮಾರುಕಟ್ಟೆ",
    "price": "ಬೆಲೆ",
    "fertilizer": "ಗೊಬ್ಬರ",
    "seed": "ಬೀಜ",
    "weather": "ಹವಾಮಾನ",
    "tomato": "ಟೊಮೆಟೊ",
    "rice": "ಅಕ್ಕಿ",
    "coconut": "ತೆಂಗಿನಕಾಯಿ"
}


def split_text(text, max_bytes=450):
    """Split text into manageable UTF-8 chunks."""

    words = text.split()
    chunks = []
    current_chunk = []

    for word in words:
        candidate = " ".join(current_chunk + [word])

        if (
            len(candidate.encode("utf-8")) > max_bytes
            and current_chunk
        ):
            chunks.append(" ".join(current_chunk))
            current_chunk = [word]
        else:
            current_chunk.append(word)

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return chunks


def translate_with_google(
    text,
    source_code,
    target_code
):
    """Translate using Google Cloud Translation."""

    if not GOOGLE_TRANSLATE_API_KEY:
        raise ValueError("Google API key is not configured.")

    chunks = split_text(text, max_bytes=10000)
    translated_chunks = []

    for chunk in chunks:
        response = requests.post(
            GOOGLE_API_URL,
            params={
                "key": GOOGLE_TRANSLATE_API_KEY
            },
            json={
                "q": chunk,
                "source": source_code,
                "target": target_code,
                "format": "text"
            },
            timeout=20
        )

        response.raise_for_status()

        data = response.json()

        translations = (
            data.get("data", {})
            .get("translations", [])
        )

        if not translations:
            raise ValueError(
                "Google returned no translation."
            )

        translated = translations[0].get(
            "translatedText", ""
        )

        if not translated:
            raise ValueError(
                "Google returned empty translation."
            )

        translated_chunks.append(
            html.unescape(translated)
        )

    return " ".join(translated_chunks)


def translate_with_mymemory(
    text,
    source_code,
    target_code
):
    """Fallback translation using MyMemory."""

    chunks = split_text(text, max_bytes=450)
    translated_chunks = []

    for chunk in chunks:
        response = requests.get(
            MYMEMORY_API_URL,
            params={
                "q": chunk,
                "langpair": (
                    f"{source_code}|{target_code}"
                )
            },
            timeout=20
        )

        response.raise_for_status()

        data = response.json()

        if str(data.get("responseStatus")) != "200":
            raise ValueError(
                "MyMemory could not translate the text."
            )

        translated = (
            data.get("responseData", {})
            .get("translatedText", "")
        )

        if not translated:
            raise ValueError(
                "MyMemory returned empty translation."
            )

        translated_chunks.append(
            html.unescape(translated)
        )

    return " ".join(translated_chunks)


def translate_text(
    text,
    source_language,
    target_language
):
    """Main translation function."""

    if not text or not text.strip():
        return {
            "status": "error",
            "message": "Please enter text to translate."
        }

    if source_language not in LANGUAGES:
        return {
            "status": "error",
            "message": "Unsupported source language."
        }

    if target_language not in LANGUAGES:
        return {
            "status": "error",
            "message": "Unsupported target language."
        }

    original_text = text.strip()

    if source_language == target_language:
        return {
            "status": "success",
            "translated_text": original_text,
            "source": "No translation required."
        }

    # Common English agricultural words.
    if (
        source_language == "English"
        and target_language == "Kannada"
        and original_text.lower() in COMMON_KANNADA
    ):
        return {
            "status": "success",
            "translated_text": COMMON_KANNADA[
                original_text.lower()
            ],
            "source": "FarmSmart AI agricultural dictionary",
            "source_language": source_language,
            "target_language": target_language
        }

    source_code = LANGUAGES[source_language]
    target_code = LANGUAGES[target_language]

    # Try Google first.
    if GOOGLE_TRANSLATE_API_KEY:
        try:
            translated = translate_with_google(
                original_text,
                source_code,
                target_code
            )

            return {
                "status": "success",
                "translated_text": translated,
                "source": "Google Cloud Translation",
                "source_language": source_language,
                "target_language": target_language
            }

        except (
            requests.RequestException,
            ValueError,
            KeyError
        ):
            # Continue to MyMemory fallback.
            pass

    # Use MyMemory if Google is unavailable
    # or its API key has not been configured.
    try:
        translated = translate_with_mymemory(
            original_text,
            source_code,
            target_code
        )

        return {
            "status": "success",
            "translated_text": translated,
            "source": "MyMemory Translation API (fallback)",
            "source_language": source_language,
            "target_language": target_language
        }

    except (
        requests.RequestException,
        ValueError,
        KeyError
    ):
        return {
            "status": "error",
            "message": (
                "Both translation services are currently "
                "unavailable. Please check your internet "
                "connection and try again."
            )
        }


@translator_bp.before_request
def require_farmer_login():
    if "farmer_id" not in session:
        return redirect(url_for("login"))


@translator_bp.route("/translate", methods=["GET", "POST"])
def translate():

    translated_text = None
    error = None
    translation_source = None

    original_text = ""
    source_language = "English"
    target_language = "Kannada"

    if request.method == "POST":

        original_text = request.form.get(
            "text", ""
        ).strip()

        source_language = request.form.get(
            "source_language", "English"
        )

        target_language = request.form.get(
            "target_language", "Kannada"
        )

        result = translate_text(
            original_text,
            source_language,
            target_language
        )

        if result.get("status") == "success":

            translated_text = result.get(
                "translated_text"
            )

            translation_source = result.get(
                "source"
            )

        else:
            error = result.get("message")

    return render_template(
        "translate.html",
        languages=LANGUAGES,
        translated_text=translated_text,
        error=error,
        original_text=original_text,
        source_language=source_language,
        target_language=target_language,
        translation_source=translation_source
    )