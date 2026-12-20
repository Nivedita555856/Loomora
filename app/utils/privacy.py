import re

EMAIL_RE = re.compile(r"\S+@\S+")
DIGITS_RE = re.compile(r"\d{6,}")


def clean_search_term(term: str | None) -> str:
    if not term:
        return ""
    term = " ".join(term.strip().lower().split())[:60]
    if EMAIL_RE.search(term) or DIGITS_RE.search(term):
        return "[redacted]"
    return term
