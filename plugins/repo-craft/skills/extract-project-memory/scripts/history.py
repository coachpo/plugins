"""List project sessions or page through one session's text as JSON Lines."""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from attachments import attachments
from transcripts import discover, messages


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("list", "read"))
    parser.add_argument("--source", required=True, choices=("codex", "claude"))
    parser.add_argument("--project", required=True, action="append", type=Path,
                        help="Project root; repeat for verified worktrees or former paths")
    parser.add_argument("--store", type=Path, help="Override the selected host's config directory")
    parser.add_argument("--session", help="Session id from list; required for read")
    parser.add_argument("--since", type=instant, help="Inclusive ISO 8601 timestamp (default zone UTC)")
    parser.add_argument("--until", type=instant, help="Exclusive ISO 8601 timestamp (default zone UTC)")
    parser.add_argument("--query", help="Case-insensitive literal text filter")
    parser.add_argument("--offset", type=int, default=0, help="next_offset from the previous page")
    parser.add_argument("--limit", type=int, help="Sessions to scan (list: 50) or text characters (read: 12000)")
    args = parser.parse_args()
    if args.limit is None:
        args.limit = 50 if args.action == "list" else 12000
    if args.action == "read" and not args.session:
        parser.error("read requires --session")
    if args.limit < 1 or args.offset < 0:
        parser.error("--limit must be positive and --offset nonnegative")
    if args.since and args.until and args.since >= args.until:
        parser.error("--since must precede --until")
    if not args.store:
        var, default = ("CODEX_HOME", ".codex") if args.source == "codex" else ("CLAUDE_CONFIG_DIR", ".claude")
        args.store = Path(os.environ.get(var) or Path.home() / default)
    args.store = args.store.expanduser().absolute()
    args.project = [p.expanduser().resolve() for p in args.project]
    return args


def emit(**fields):
    print(json.dumps(fields, ensure_ascii=False, separators=(",", ":")))


def select(log, end, args, gaps):
    query = (args.query or "").casefold()
    for line, timestamp, role, text, documents in messages(log, args.project, gaps, end):
        if args.since or args.until:
            try:
                dt = instant(timestamp or "")
            except (ValueError, AttributeError):
                gaps["undated_message"] += 1
                continue
            if (args.since and dt < args.since) or (args.until and dt >= args.until):
                continue
        location = dict(segment=log.segment, line=line, timestamp=timestamp)
        if text.strip() and query in text.casefold():
            yield dict(location, role=role, text=text)
        if role == "user":
            for name, body in attachments(log.source, args.store, text, documents, gaps):
                if query in body.casefold():
                    yield dict(location, role="attachment", attachment=name, text=body)


def read_page(items, offset, limit):
    position = 0
    stop = offset + limit
    for item in items:
        if position >= stop:
            return stop
        text = item["text"]
        start = max(0, offset - position)
        part = text[start:stop - position]
        if part:
            emit(**dict(item, start=start, text=part))
        position += len(text)
        if position > stop:
            return stop
    return None


def main():
    args = arguments()
    gaps = Counter()
    sessions = discover(args.source, args.store, args.project, args.session, gaps)
    if args.session and not sessions:
        gaps["session_not_found"] += 1
    counts = Counter()
    next_offset = None
    keys = sorted(sessions)
    if args.action == "list":
        end = args.offset + args.limit
        keys = keys[args.offset:end]
        if end < len(sessions):
            next_offset = end
    for key in keys:
        chain, cwd, issues = sessions[key]
        log = chain[-1][0]
        items = (item for part, end in chain for item in select(part, end, args, issues))
        if args.action == "list":
            roles = Counter(item["role"] for item in items)
            if not roles and not issues and (args.query or args.since or args.until):
                continue
            emit(session=key, archived=log.archived, cwd=cwd, parent=log.parent, fork=log.fork,
                 delegated=log.delegated, segments=[part.segment for part, _ in chain],
                 messages=sum(roles.values()) - roles["attachment"], attachments=roles["attachment"],
                 issues=issues)
        else:
            next_offset = read_page(items, args.offset, args.limit)
            gaps.update(issues)
        status = "unknown" if log.archived is None else "archived" if log.archived else "active"
        counts[status] += 1
    emit(source=args.source, discovered=len(sessions), listed=counts, gaps=gaps, next_offset=next_offset)


if __name__ == "__main__":
    main()
