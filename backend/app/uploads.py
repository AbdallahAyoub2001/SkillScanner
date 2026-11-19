"""Validate untrusted files as data. Never execute or import uploaded content."""

from pathlib import PurePosixPath
import re
import yaml
from fastapi import HTTPException
from .preprocessing import normalize_text

MAX_BYTES = 10 * 1024 * 1024
MAX_FILES = 100
EXTENSIONS = {
    ".md",
    ".txt",
    ".py",
    ".sh",
    ".bash",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".csv",
    ".sql",
    ".ps1",
    ".rb",
    ".r",
    ".zsh",
    ".mjs",
    ".cjs",
    ".bat",
    ".cmd",
    ".pl",
    ".php",
    ".go",
    ".rs",
    ".lua",
    ".html",
    ".css",
    ".xml",
    ".ini",
    ".cfg",
}


def validate_files(files: list[tuple[str, bytes]]) -> dict:
    if not files or len(files) > MAX_FILES:
        raise HTTPException(422, "Choose between 1 and 100 files.")
    if sum(len(data) for _, data in files) > MAX_BYTES:
        raise HTTPException(413, "The complete skill must be 10 MB or smaller.")
    documents = []
    seen = set()
    for name, data in files:
        path = PurePosixPath(name)
        if (
            not name
            or "\\" in name
            or path.is_absolute()
            or any(p in {"..", "."} for p in name.split("/"))
            or any(ord(c) < 32 for c in name)
        ):
            raise HTTPException(
                422,
                "File paths must be relative and cannot contain traversal segments.",
            )
        if str(path).casefold() in seen:
            raise HTTPException(422, "Duplicate file paths are not allowed.")
        seen.add(str(path).casefold())
        if path.suffix.lower() not in EXTENSIONS:
            raise HTTPException(
                422,
                f"Unsupported file type: {path.suffix or 'no extension'}. Upload text source files, not archives or binaries.",
            )
        try:
            content = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(422, f"{name} must be UTF-8 text.")
        if "\x00" in content:
            raise HTTPException(422, f"{name} appears to be binary.")
        documents.append({"path": str(path), "content": content, "size": len(data)})
    skills = [
        d for d in documents if PurePosixPath(d["path"]).name.lower() == "skill.md"
    ]
    if len(skills) != 1:
        raise HTTPException(
            422, "Select exactly one SKILL.md together with its supporting files."
        )
    match = re.match(r"\A---\s*\n(.*?)\n---(?:\s*\n|\s*$)", skills[0]["content"], re.S)
    try:
        metadata = yaml.safe_load(match.group(1)) if match else None
    except yaml.YAMLError:
        metadata = None
    if not isinstance(metadata, dict) or any(
        not isinstance(metadata.get(k), str) or not metadata[k].strip()
        for k in ("name", "description")
    ):
        raise HTTPException(
            422,
            "SKILL.md needs YAML front matter with a non-empty name and description.",
        )
    # Folder selection includes a root folder name; training paths are skill-relative.
    root = PurePosixPath(skills[0]["path"]).parent
    for document in documents:
        try:
            document["path"] = str(PurePosixPath(document["path"]).relative_to(root))
        except ValueError:
            raise HTTPException(
                422,
                "All supporting files must be inside the folder containing SKILL.md.",
            )
        document["content"] = document["content"][:100_000]
    documents.sort(
        key=lambda d: (PurePosixPath(d["path"]).name.lower() != "skill.md", d["path"])
    )
    return {"name": metadata["name"], "documents": documents}


def model_parts(documents: list[dict]) -> list[str]:
    """Match notebook read_case: SKILL.md first, sorted file headers, 100k chars/file."""
    return [
        d["content"]
        if d["path"].lower() == "skill.md"
        else f"\n### FILE: {d['path']}\n{d['content']}"
        for d in documents
    ]


def model_text(documents: list[dict]) -> str:
    return normalize_text("\n".join(model_parts(documents)))
