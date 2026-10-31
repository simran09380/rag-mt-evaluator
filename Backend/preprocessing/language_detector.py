
from langdetect import detect
from langdetect.lang_detect_exception import LangDetectException


def detect_language(text: str):
    """
    Detect the language of a text safely.

    Returns None when the text is empty or
    language detection is unsuccessful.
    """

    if not isinstance(text, str) or not text.strip():
        return None

    try:
        return detect(text.strip())
    except LangDetectException:
        return None
