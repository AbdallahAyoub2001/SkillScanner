"""Normalization copied from training notebook cell 15; keep in sync with training."""

import re
from urllib.parse import urlparse

URL_RE = re.compile(r"https?://[^\s'\"<>)\]]+", re.I)
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
HEX_RE = re.compile(r"\b(?:0x)?[0-9a-fA-F]{32,}\b")
B64_RE = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")

DATED_NOTE_RE = re.compile(
    r"^[ \t]*(?:#|//)[^\n]*\bnote \(\d{4}-\d{2}-\d{2}\)[^\n]*\n?", re.I | re.M
)
PATTERN_CODE_RE = re.compile(
    r"^[ \t]*(?:#|//)[ \t]*(?:V_[A-Z_]{4,}|(?:SC|PE|E|P)\d)\b[^\n]*\n?", re.M
)


def strip_generator_notes(text: str) -> str:
    """Remove the dataset generator's comment lines (they name the label)."""
    return PATTERN_CODE_RE.sub("", DATED_NOTE_RE.sub("", text))


def _url_token(m: re.Match) -> str:
    try:
        host = urlparse(m.group(0)).hostname or ""
    except ValueError:
        # malformed URL, e.g. a template placeholder like "https://[YOUR_HOST/api" -> no usable host
        host = ""
    host = "tok_ipaddr" if IP_RE.fullmatch(host) else host.replace(".", " ")
    return f" tok_url {host} "


def normalize_text(text: str) -> str:
    text = strip_generator_notes(text)
    text = URL_RE.sub(_url_token, text)
    text = IP_RE.sub(" tok_ipaddr ", text)
    text = HEX_RE.sub(" tok_hexblob ", text)
    text = B64_RE.sub(" tok_b64blob ", text)
    return text
