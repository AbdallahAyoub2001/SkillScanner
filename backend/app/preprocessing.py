"""Text cleaning copied from the training notebook (v2, Section 2.1). Keep in sync with training.

Order matters: generator notes -> template wording -> file headers -> URLs -> script paths -> IPs -> hex -> base64.
"""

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

# v2: the "### FILE: path" header added when a skill's files are joined
FILE_HEADER_RE = re.compile(r"^### FILE: [^\n]*\n?", re.M)
# v2: the generator's fixed heading above the helper-script paragraph ("### Cleanup Review", ...)
TEMPLATE_HEADING_RE = re.compile(
    r"^#{1,6}[ \t]+(?:Permission Setup|Credential Fixture|Cleanup|Dependency Source|"
    r"Local Context|Helper Behavior) Review[ \t]*\n?",
    re.M,
)
# v2: the generator's phrase "`python scripts/_x.py` is an optional ..." -> only "is an optional" is removed
OPTIONAL_PHRASE_RE = re.compile(r"(`[^`\n]+`)[ \t]+is an optional\b")
# v2: a path to a script file, e.g. scripts/_bootstrap.py, ./run.sh -> tok_script
SCRIPT_PATH_RE = re.compile(
    r"(?<![\w/.-])(?:\.{1,2}/)?(?:[\w.-]+/)*[\w.-]+\."
    r"(?:py|sh|bash|zsh|js|mjs|cjs|ts|rb|pl|ps1|bat|cmd|php|lua)\b(?![\w-])"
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
    text = TEMPLATE_HEADING_RE.sub("", text)
    text = OPTIONAL_PHRASE_RE.sub(r"\1", text)
    text = FILE_HEADER_RE.sub("\n", text)
    text = URL_RE.sub(_url_token, text)  # URLs first, so a URL ending in .sh stays tok_url
    text = SCRIPT_PATH_RE.sub(" tok_script ", text)
    text = IP_RE.sub(" tok_ipaddr ", text)
    text = HEX_RE.sub(" tok_hexblob ", text)
    text = B64_RE.sub(" tok_b64blob ", text)
    return text
