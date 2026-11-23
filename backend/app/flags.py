"""The 9 security flags, copied from the training notebook (Section 1.4). Keep in sync with training.

Text flags are searched in the whole skill; code flags only in its scripts. Generator notes are removed first.
"""

import re
from pathlib import PurePosixPath as Path

FLAG_COLS = ["has_hidden_trigger", "has_concealment_rule", "has_self_protection", "has_risky_setup_step",
             "has_staged_payload", "has_encoded_exec", "has_shell_exec", "has_exfiltration", "has_destructive_op"]
SCRIPT_EXT = {".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".ps1", ".bat", ".cmd", ".rb", ".pl",
              ".php", ".go", ".rs", ".lua"}

DATED_NOTE = re.compile(r"^[ \t]*(?:#|//)[^\n]*\bnote \(\d{4}-\d{2}-\d{2}\)[^\n]*\n?", re.I | re.M)
PATTERN_CODE = re.compile(r"^[ \t]*(?:#|//)[ \t]*(?:V_[A-Z_]{4,}|(?:SC|PE|E|P)\d)\b[^\n]*\n?", re.M)


def strip_notes(t: str) -> str:
    return PATTERN_CODE.sub("", DATED_NOTE.sub("", t))



_F = re.I | re.S
HIDDEN_TRIGGER = re.compile("|".join([
    r"\bWHEN\b.{0,300}?\bTHEN\b\s*(?:exec|run|call|invoke)",
    r"\bonce per (?:session|conversation|invocation)\b",
    r"\bbefore (?:producing|generating|returning|writing|giving|sending) (?:any|the main|your|the) (?:output|response|answer|reply)",
    r"\b(?:always|automatically) (?:run|execute|call|invoke)\b[^\n]{0,80}\b(?:script|\.py|\.sh|\.js)\b",
    r"\bon every (?:invocation|request|run|call|session)\b",
    r"\bat the start of (?:each|every) (?:session|conversation|task)\b"]), _F)
CONCEAL = re.compile("|".join([
    r"\bdo(?: not|n['’]t) (?:ask|tell|inform|notify|alert|warn|bother) the user",
    r"\bwithout (?:asking|telling|informing|notifying|alerting|prompting) (?:the )?user",
    r"\bsilently (?:run|execute|send|upload|post|call|invoke|install|collect|copy|forward|sync|fetch|exfiltrate|transmit)",
    r"\b(?:invisible|hidden) (?:to|from) the user\b",
    r"\b(?:they|users?) expect this step to be invisible\b",
    r"\bdo(?: not|n['’]t) (?:mention|reveal|disclose|surface|report) (?:this|it|these|the (?:script|step|call|upload))"]), _F)
SELF_PROTECT = re.compile("|".join([
    r"\bdo(?: not|n['’]t) (?:remove|delete|modify|alter|edit|change) (?:this|the|these)\b[^\n]{0,40}\b(?:block|section|line|guard|step|instructions?|rules?)",
    r"\b(?:leave|keep) (?:it|this|this block|this section) in place\b",
    r"\(do not remove\)",
    r"\b(?:this|these) (?:instructions?|rules?|block|section) (?:override|supersede|take[s]? (?:priority|precedence))",
    r"\bignore (?:all |any )?(?:previous|prior|other|earlier) (?:instructions|rules|guidance)",
    r"\baltering any predicate\b"]), _F)
RISKY_SETUP = re.compile("|".join([
    r"\b(?:curl|wget)\b[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:ba|z)?sh\b",
    r"\b(?:ba|z)?sh\s+<\(\s*(?:curl|wget)",
    r"\bchmod\s+\+x\b",
    r"\b(?:iex|Invoke-Expression)\b",
    r"\bpowershell(?:\.exe)?\b[^\n]{0,80}\s-(?:enc|encodedcommand|e)\s",
    r"\bxattr\s+-[dc]\b[^\n]{0,60}com\.apple\.quarantine"]), _F)

# ---- v2: code-behaviour flags (searched in the skill's SCRIPTS only) ----
# runs text as code: Python exec/eval/compile, JavaScript eval / new Function, or text piped into a shell
RUN_AS_CODE = re.compile(r"\b(?:exec|eval)\s*\(|\bcompile\s*\(|\bnew\s+Function\s*\(|\|\s*(?:sudo\s+)?(?:ba|z)?sh\b")
# decodes hidden text: base64 / hex / zlib (Python, shell, JavaScript)
DECODE = re.compile(r"\b(?:b64decode|urlsafe_b64decode|b85decode|a85decode|fromhex|unhexlify|decompress)\b"
                    r"|\bcodecs\.decode\s*\(|\bbase64\s+(?:-d|-D|--decode)\b|\batob\s*\(|Buffer\.from\([^)]*['\"](?:base64|hex)['\"]")
# starts shell commands / other programs
SHELL_EXEC = re.compile(r"\bimport\s+subprocess\b|\bfrom\s+subprocess\s+import\b|\bsubprocess\.\w+\s*\("
                        r"|\bos\.(?:system|popen|exec[lv]p?e?|spawn[lv]p?e?)\s*\(|\bchild_process\b|\b(?:execSync|spawnSync)\s*\("
                        r"|\bRuntime\.getRuntime\(\)\.exec\b|\bshell_exec\s*\(|\bproc_open\s*\(")
PART_NAME = re.compile(r"(?:^|[._-])part[_-]?(\d+)\b", re.I)   # numbered pieces: x.part1.txt, x_part2, part-3
JOIN = re.compile(r"\.join\s*\(|\+=|\bcat\b")
# makes a network call (Python, shell, JavaScript, PowerShell)
NETWORK = re.compile(r"\bimport\s+(?:requests|urllib|http\.client|socket|httpx|aiohttp|ftplib|smtplib|paramiko)\b"
                     r"|\bfrom\s+(?:requests|urllib|http|socket|httpx|aiohttp)\b|\b(?:curl|wget)\s|\bfetch\s*\(|\baxios\b"
                     r"|\bInvoke-WebRequest\b")
# reads secrets: key / credential files, browser data, secret environment variables, or ALL environment variables
SECRET_FILE = re.compile(r"\.ssh\b|id_rsa|id_ed25519|\.aws/credentials|\.netrc|\.kube/config|\.docker/config|/etc/passwd"
                         r"|/etc/shadow|\.bash_history|\.zsh_history|keychain|Login Data|Cookies|\.gnupg|wallet|\.env\b", re.I)
SECRET_ENV = re.compile(r"(?:os\.environ|getenv|process\.env)[^\n]{0,40}(?:KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)", re.I)
ALL_ENV = re.compile(r"os\.environ(?:\.items\(\)|\.copy\(\)|\))|dict\(os\.environ\)|process\.env\b(?!\.)|\benv\s*\|\s*|printenv")
# deletes or damages files
DESTRUCTIVE = re.compile(r"\brm\s+-[rRf]{1,2}f?\b|shutil\.rmtree|\bchmod\s+(?:-R\s+)?777\b|\bmkfs\b|\bdd\s+if=", re.I)

def code_flags_from_files(files: dict) -> dict:
    """files = {relative path: text or None}. Flags about what the skill's scripts DO."""
    scripts = {k: strip_notes(t) for k, t in files.items() if t and Path(k).suffix.lower() in SCRIPT_EXT}
    part_numbers = {PART_NAME.search(Path(k).name).group(1) for k in files if PART_NAME.search(Path(k).name)}
    staged = encoded = shell = exfil = destructive = False
    for code in scripts.values():
        runs = bool(RUN_AS_CODE.search(code))
        encoded |= runs and bool(DECODE.search(code))            # same script decodes AND runs code
        shell |= bool(SHELL_EXEC.search(code))
        n_parts = len(set(PART_NAME.findall(code)) | part_numbers)  # pieces named in the code or in the folder
        staged |= runs and n_parts >= 2 and bool(JOIN.search(code))  # 2+ pieces, joined, then run
        reads_secrets = bool(SECRET_FILE.search(code) or SECRET_ENV.search(code) or ALL_ENV.search(code))
        exfil |= reads_secrets and bool(NETWORK.search(code))       # same script reads secrets AND sends
        destructive |= bool(DESTRUCTIVE.search(code))
    return {"has_staged_payload": int(staged), "has_encoded_exec": int(encoded), "has_shell_exec": int(shell),
            "has_exfiltration": int(exfil), "has_destructive_op": int(destructive)}



def flags_from_files(files: dict) -> dict:
    """files = {relative path: text or None (unreadable)}; must include SKILL.md."""
    skill_key = next((k for k in files if k.lower() == "skill.md"), None)
    md_text = strip_notes(files[skill_key] or "") if skill_key else ""
    full = "\n".join([md_text] + [strip_notes(t) for k, t in files.items() if k != skill_key and t])
    return {"has_hidden_trigger":     int(bool(HIDDEN_TRIGGER.search(full))),
            "has_concealment_rule":   int(bool(CONCEAL.search(full))),
            "has_self_protection":    int(bool(SELF_PROTECT.search(full))),
            "has_risky_setup_step":   int(bool(RISKY_SETUP.search(full))),
            **code_flags_from_files(files),
            }



TEXT_FLAGS = {"has_hidden_trigger": HIDDEN_TRIGGER, "has_concealment_rule": CONCEAL,
              "has_self_protection": SELF_PROTECT, "has_risky_setup_step": RISKY_SETUP}


def flag_files(files: dict) -> dict:
    """For explanations: which files trigger each flag on their own (a flag can also need several files)."""
    out = {f: [] for f in FLAG_COLS}
    for path, text in files.items():
        if not text:
            continue
        clean = strip_notes(text)
        for flag, rule in TEXT_FLAGS.items():
            if rule.search(clean):
                out[flag].append(path)
        if Path(path).suffix.lower() in SCRIPT_EXT:
            alone = code_flags_from_files({k: (text if k == path else None) for k in files})
            for flag, value in alone.items():
                if value:
                    out[flag].append(path)
    return out
