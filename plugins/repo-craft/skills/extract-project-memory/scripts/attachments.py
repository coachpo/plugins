"""Resolve user-supplied text evidence, not paths found in conversation prose."""

import re
from pathlib import Path
from uuid import UUID


def codex_files(text, store, gaps):
    root = store / "attachments"
    seen = set()
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        if line in ("# Files pasted by the user:", "# Files mentioned by the user:"):
            continue
        if not line.startswith("## ") or line == "## My request:":
            break

        # A transcript can contain arbitrary paths. Only open plain text inside
        # the selected store's own attachment directory, never a referenced repo file.
        path = Path(line.rpartition(": ")[2])
        try:
            relative = path.relative_to(root)
            directory, name = relative.parts
            UUID(directory)
        except ValueError:
            gaps["attachment_needs_review"] += 1
            continue
        if relative in seen:
            continue
        seen.add(relative)
        if path.suffix.lower() not in (".txt", ".md", ".markdown", ".rst"):
            gaps["attachment_needs_review"] += 1
            continue
        try:
            if root.is_symlink() or path.parent.is_symlink() or path.is_symlink() or not path.is_file():
                gaps["attachment_unavailable"] += 1
                continue
            body = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            gaps["attachment_unavailable"] += 1
            continue
        if not body.strip() or "\0" in body:
            gaps["attachment_unavailable"] += 1
            continue
        yield str(relative), body


def attachments(source, store, text, documents, gaps):
    if source == "codex":
        if text.lstrip().startswith(("# Files pasted by the user:", "# Files mentioned by the user:")):
            yield from codex_files(text, store, gaps)
        return

    # Claude Code normally expands pasted text into the prompt itself. A bare
    # placeholder is not a globally unique key into the user's paste history.
    if re.search(r"\[Pasted text #\d+[^]\n]*\]", text):
        gaps["unresolved_paste"] += 1
    for index, document in enumerate(documents, 1):
        block = document.get("source") or {}
        body = block.get("data")
        if block.get("type") == "text" and isinstance(body, str) and body.strip():
            yield f"document-{index}", body
        else:
            gaps["attachment_needs_review"] += 1
