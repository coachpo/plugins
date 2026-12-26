"""Read local session metadata and conversational text, never tool payloads."""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

try:
    from compression import zstd
except ImportError:
    zstd = None

READ_ERRORS = (OSError, EOFError) + ((zstd.ZstdError,) if zstd else ())


@dataclass
class Session:
    path: Path
    source: str
    id: str
    archived: bool | None
    cwd: str
    parent: str | None = None
    fork: str | None = None
    delegated: bool = False
    history_base: dict | None = None

    @property
    def segment(self):
        if self.source == "codex":
            stem = self.path.name.removesuffix(".zst").removesuffix(".jsonl")
            return stem.partition("_")[2] or self.id
        return self.id


def records(path: Path, gaps: Counter):
    if path.suffix == ".zst" and not zstd:
        gaps["zstd_unavailable"] += 1
        return
    opener = zstd.open if path.suffix == ".zst" else open
    try:
        with opener(path, "rb") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    if isinstance(record, dict):
                        yield number, record
                        continue
                except ValueError:
                    pass
                gaps["invalid_record"] += 1
    except READ_ERRORS:
        gaps["unreadable_file"] += 1


def in_project(cwd, projects):
    if not isinstance(cwd, str) or not os.path.isabs(cwd):
        return False
    path = Path(cwd).resolve()
    return any(path.is_relative_to(project) for project in projects)


def context_cwd(source, row):
    kind = row.get("type")
    if source == "claude":
        return row.get("relocatedCwd") if kind == "relocated" else row.get("cwd")
    if kind in ("session_meta", "turn_context") and isinstance(row.get("payload"), dict):
        return row["payload"].get("cwd")


def codex_session(path, archived, gaps):
    # The first header belongs to the thread. A fork can copy older headers.
    for _, row in records(path, gaps):
        if row.get("type") == "session_meta":
            meta = row.get("payload")
            if not isinstance(meta, dict) or not isinstance(meta.get("id"), str) or not meta.get("cwd"):
                break
            source = meta.get("source")
            agent = source.get("subagent") if isinstance(source, dict) else None
            spawn = agent.get("thread_spawn", {}) if isinstance(agent, dict) else {}
            parent = meta.get("parent_thread_id") or spawn.get("parent_thread_id")
            internal = isinstance(source, dict) and "internal" in source
            delegated = internal or agent is not None or meta.get("thread_source") in (
                "guardian_review", "memory_consolidation", "subagent"
            )
            return Session(path, "codex", meta["id"], archived, meta["cwd"],
                           parent, meta.get("forked_from_id"), delegated, meta.get("history_base"))
    gaps["missing_metadata"] += 1


def claude_session(path, parent, projects, gaps):
    # /cd preserves the initial cwd; either project may have relevant turns.
    initial = next((r["cwd"] for _, r in records(path, gaps) if r.get("cwd")), None)
    if in_project(initial, projects):
        return Session(path, "claude", path.stem, None, initial, parent, delegated=bool(parent))
    try:
        with path.open("rb") as stream:
            stream.seek(max(0, path.stat().st_size - 65536))
            for line in reversed(stream.readlines()):
                if b'"relocatedCwd"' in line:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(row, dict) and row.get("type") == "relocated":
                        return Session(path, "claude", path.stem, None, row.get("relocatedCwd"),
                                       parent, delegated=bool(parent))
    except OSError:
        gaps["unreadable_file"] += 1
        return
    if initial:
        return Session(path, "claude", path.stem, None, initial, parent, delegated=bool(parent))
    gaps["missing_metadata"] += 1


def codex_files(directory, session_id, gaps, failed, heads):
    for folder, _, names in os.walk(directory, onerror=failed):
        names = set(names)
        for name in sorted(names):
            if not name.startswith("rollout-") or not name.endswith((".jsonl", ".jsonl.zst")):
                continue
            plain = name.removesuffix(".zst")
            if plain != name and plain in names:
                continue
            stem = plain.removesuffix(".jsonl").partition("_")[0]
            owner = re.sub(r"^rollout-\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d-", "", stem)
            if session_id and owner != session_id:
                continue
            # Select by creation timestamp before opening the file. A missing
            # decoder or a changed cwd must not restore a superseded revision.
            heads[owner] = max(name, heads.get(owner, ""))
            log = codex_session(Path(folder) / name, directory.name == "archived_sessions", gaps)
            if log and log.id != owner:
                gaps["inconsistent_thread_id"] += 1
                continue
            yield log


def claude_files(directory, session_id, projects, gaps, failed):
    for folder, dirs, names in os.walk(directory, onerror=failed):
        relative = Path(folder).relative_to(directory).parts
        if len(relative) == 2:
            dirs[:] = [d for d in dirs if d == "subagents"]
        if len(relative) == 1:
            parent = None
        elif len(relative) >= 3 and relative[2] == "subagents":
            parent = relative[1]
        else:
            continue
        for name in sorted(names):
            if not name.endswith(".jsonl") or (session_id and name != session_id + ".jsonl"):
                continue
            if parent and not name.startswith("agent-"):
                continue
            path = Path(folder) / name
            try:
                UUID(parent or path.stem)  # Reject orphaned and superseded transcript copies.
            except ValueError:
                continue
            yield claude_session(path, parent, projects, gaps)


def discover(source, root, projects, session_id, gaps):
    def failed(_):
        gaps["unreadable_directory"] += 1

    grouped = {}
    heads = {}
    locations = ("sessions", "archived_sessions") if source == "codex" else ("projects",)
    for name in locations:
        directory = root / name
        if not directory.is_dir():
            gaps[name + "_missing"] += 1
            continue

        if source == "codex":
            files = codex_files(directory, session_id, gaps, failed, heads)
        else:
            files = claude_files(directory, session_id, projects, gaps, failed)
        for log in files:
            if not log or (session_id and log.id != session_id):
                continue
            parts = grouped.setdefault(log.id, {})
            if log.segment in parts:
                gaps["duplicate_files"] += 1
                try:
                    if parts[log.segment].path.stat().st_mtime_ns >= log.path.stat().st_mtime_ns:
                        continue
                except OSError:
                    gaps["unreadable_file"] += 1
                    continue
            parts[log.segment] = log

    sessions = {}
    for key, parts in grouped.items():
        issues = Counter()
        chain = history(parts, issues)
        head = chain[-1][0]
        if source == "codex" and head.path.name != heads[key]:
            gaps["unavailable_current_revision"] += 1
            continue
        match = next((p.cwd for p, _ in reversed(chain) if in_project(p.cwd, projects)), None)
        if not match and session_id:
            # Only scan intervening contexts for an explicitly identified thread.
            contexts = (context_cwd(source, row) for part, end in chain
                        for _, row in current_records(part, end, issues))
            match = next((cwd for cwd in contexts if in_project(cwd, projects)), None)
        if match:
            sessions[key] = (chain, match, issues)
    return sessions


def history(parts, gaps):
    """Resolve the current rollout and its immutable prefixes, oldest first."""
    # Codex names revisions by creation time. Archiving or compressing an older
    # file can change its mtime without making its discarded turns current.
    log = max(parts.values(), key=lambda p: p.path.name)
    chain = [(log, None)]
    seen = {log.segment}
    while log.history_base:
        # HistoryPosition.thread_id identifies a physical rollout, not a session.
        base = log.history_base
        key = base.get("thread_id")
        end = base.get("end_ordinal_exclusive")
        if end == 0:
            break
        if key not in parts:
            # A fork or subagent can inherit history owned by another thread.
            # Do not import its messages under the child's identity.
            if not (log.fork or log.parent):
                gaps["missing_history_base"] += 1
            break
        if key in seen or not isinstance(end, int) or end < 0:
            gaps["invalid_history_base"] += 1
            break
        seen.add(key)
        log = parts[key]
        chain.append((log, end))
    return chain[::-1]


def content_text(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(
        part["text"] for part in content
        if isinstance(part, dict) and part.get("type") in ("text", "Text", "input_text", "output_text")
        and isinstance(part.get("text"), str)
    )


def codex_text(row):
    payload = row.get("payload")
    if not isinstance(payload, dict):
        return
    kind = payload.get("type")
    if row.get("type") == "event_msg":
        if kind in ("user_message", "agent_message"):
            role = "user" if kind == "user_message" else "assistant"
            return role, payload.get("message"), False
        if kind == "item_completed":
            item = payload.get("item")
            if isinstance(item, dict) and item.get("type") in ("UserMessage", "AgentMessage"):
                role = "user" if item["type"] == "UserMessage" else "assistant"
                return role, content_text(item.get("content")), False
    if row.get("type") == "response_item" and kind == "message":
        if payload.get("role") in ("user", "assistant"):
            return payload["role"], content_text(payload.get("content")), True


def current_records(log, end, gaps):
    ordinal = (log.history_base or {}).get("end_ordinal_exclusive", 0)
    for line, row in records(log.path, gaps):
        if end is not None:
            ordinal = row.get("ordinal", ordinal)
            if ordinal >= end:
                break
            ordinal += 1
        yield line, row
    if end is not None and ordinal < end:
        gaps["incomplete_history_base"] += 1


def messages(log, projects, gaps, end=None):
    seen = set()
    events = Counter()
    entries = []
    cwd = None
    allowed = False
    for line, row in current_records(log, end, gaps):
        kind = row.get("type")
        current = context_cwd(log.source, row)
        if current and current != cwd:
            cwd = current
            allowed = in_project(cwd, projects)
            if not allowed:
                gaps["out_of_scope_context"] += 1
        if not allowed:
            continue
        documents = []
        if log.source == "codex":
            payload = row.get("payload")
            if kind == "event_msg" and isinstance(payload, dict) and payload.get("type") == "thread_rolled_back":
                gaps["rollback_check_required"] += 1
            item = codex_text(row)
            if not item:
                continue
            role, text, fallback = item
        else:
            if row.get("isCompactSummary"):
                gaps["compact_summary_skipped"] += 1
                continue
            if kind not in ("user", "assistant") or row.get("isMeta"):
                continue
            if not isinstance(row.get("message"), dict):
                continue
            uid = row.get("uuid")
            if uid and uid in seen:
                continue
            if uid:
                seen.add(uid)
            content = row["message"].get("content")
            role, text, fallback = kind, content_text(content), False
            if kind == "user" and (row.get("isSidechain") or row.get("teamName")):
                role = "agent-input"
            if role == "user" and not log.delegated and isinstance(content, list):
                documents = [p for p in content if isinstance(p, dict) and p.get("type") == "document"]
        if not documents and (not isinstance(text, str) or not text.strip()):
            continue
        if not fallback and log.source == "codex":
            events[role, text] += 1
        entries.append((line, row.get("timestamp"), role, text, fallback, documents))

    # Codex often stores the same message twice. Only events distinguish a user
    # prompt from context injected into the model's input.
    for line, timestamp, role, text, fallback, documents in entries:
        if fallback and events[role, text]:
            events[role, text] -= 1
            continue
        if role == "user":
            if log.delegated:
                role = "agent-input"
            elif fallback:
                role = "unverified-input"
        yield line, timestamp, role, text, documents
