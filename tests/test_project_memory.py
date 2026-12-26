"""Black-box checks for the project memory reader using disposable transcripts."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

READER = (Path(__file__).resolve().parents[1] / "plugins/repo-craft/skills"
          / "extract-project-memory/scripts/history.py")
PROJECT = "/work/ferry"
OTHER = "/work/ferry-old"
OLD = "2024-06-02T00:00:00Z"
NEW = "2026-02-01T10:00:00Z"


def event(text, timestamp=NEW, kind="user_message"):
    return {"type": "event_msg", "timestamp": timestamp, "payload": {"type": kind, "message": text}}


def claude(text, **fields):
    return {"type": "user", "uuid": str(uuid4()), "cwd": PROJECT, "timestamp": NEW,
            "message": {"role": "user", "content": text}, **fields}


class ReaderTests(unittest.TestCase):
    def setUp(self):
        store = tempfile.TemporaryDirectory()
        self.addCleanup(store.cleanup)
        self.store = Path(store.name)
        self.active = self.store / "sessions/2024/06/02"
        self.archive = self.store / "archived_sessions"
        self.claude = self.store / "projects/custom-name"
        for directory in (self.active, self.archive, self.claude):
            directory.mkdir(parents=True)

    def invoke(self, source, *args, session=None):
        cmd = [sys.executable, "-B", str(READER), "read" if session else "list",
               "--store", str(self.store), "--source", source, "--project", PROJECT, *args]
        if session:
            cmd.extend(["--session", session])
        output = subprocess.check_output(cmd, text=True)
        rows = [json.loads(line) for line in output.splitlines()]
        return rows[:-1], rows[-1]

    def write(self, path, *rows):
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def codex(self, folder, key, *rows, cwd=PROJECT, **extra):
        path = folder / f"rollout-2024-06-02T00-00-00-{key}.jsonl"
        self.write(path, {"type": "session_meta", "timestamp": OLD,
                          "payload": {"id": key, "cwd": cwd, **extra}}, *rows)
        return path

    def revision(self, key, segment, base, end, *rows, day=3, cwd=PROJECT):
        path = self.archive / f"rollout-2024-06-{day:02d}T00-00-00-{key}_{segment}.jsonl"
        header = {"type": "session_meta", "payload": {"id": key, "cwd": cwd,
                  "history_base": {"thread_id": base, "end_ordinal_exclusive": end}}}
        self.write(path, *(dict(row, ordinal=n) for n, row in enumerate((header, *rows), end)))
        return path

    def attachment(self, body):
        path = self.store / "attachments" / str(uuid4()) / "已粘贴的文本.txt"
        path.parent.mkdir(parents=True)
        path.write_text(body, encoding="utf-8")
        return path

    def paste(self, *files):
        links = "\n".join(f'## "preview…": {path}' for path in files)
        return f"\n# Files pasted by the user:\n\n{links}\n\nPasted text contains the user's request.\n\n## My request:\n"

    def test_rollout_chain_uses_immutable_prefixes_not_mtime(self):
        key, first, last = (str(uuid4()) for _ in range(3))
        original = self.codex(self.active, key, event("one", OLD), event("discarded"))
        self.revision(key, first, key, 2, event("two"), event("withdrawn"))
        self.revision(key, last, first, 4, event("three"), day=4)
        os.utime(original, (2000000000, 2000000000))
        rows, summary = self.invoke("codex")
        self.assertEqual(summary["listed"], {"archived": 1})
        self.assertFalse(summary["gaps"])
        self.assertEqual(rows[0]["segments"], [key, first, last])
        self.assertEqual(rows[0]["messages"], 3)
        self.assertEqual(self.invoke("codex", "--session", key)[0], rows)
        page, status = self.invoke("codex", "--limit", "4", session=key)
        tail, status = self.invoke("codex", "--offset", str(status["next_offset"]), session=key)
        self.assertIsNone(status["next_offset"])
        self.assertEqual("".join(row["text"] for row in page + tail), "onetwothree")
        self.assertEqual([r["segment"] for r in page + tail], [key, first, first, last])
        self.assertEqual(self.invoke("codex", "--query", "withdrawn")[0], [])
        self.assertEqual(self.invoke("codex", "--since", NEW)[0][0]["messages"], 2)

    def test_revert_skips_unreferenced_revision_and_reports_unavailable_base(self):
        self.codex(self.archive, "root", event("valid"))
        self.revision("root", "wrong", "root", 2, event("never"))
        self.revision("root", "head", "root", 2, event("yes"), day=4)
        self.revision("lost", "latest", "missing", 42, event("remaining"))
        self.assertEqual([r["text"] for r in self.invoke("codex", session="root")[0]], ["valid", "yes"])
        page, status = self.invoke("codex", session="lost")
        self.assertEqual([r["text"] for r in page], ["remaining"])
        self.assertEqual(status["gaps"]["missing_history_base"], 1)

    def test_inaccessible_revision_does_not_restore_retracted_requests(self):
        self.codex(self.active, "old", event("withdrawn"))
        path = self.revision("old", "new", "old", 1, event("new"))
        path.with_suffix(".jsonl.zst").write_bytes(b"invalid")
        path.unlink()
        for key in (None, "old"):
            rows, summary = self.invoke("codex", session=key)
            self.assertFalse(rows)
            self.assertEqual(summary["gaps"]["unavailable_current_revision"], 1)

    def test_revision_in_another_project_still_bounds_the_original(self):
        self.codex(self.active, "shared", event("kept"), event("withdrawn"))
        self.revision("shared", "new", "shared", 2, event("unrelated"), cwd=OTHER)
        rows, _ = self.invoke("codex")
        self.assertEqual(rows[0]["cwd"], PROJECT)
        self.assertEqual(rows[0]["messages"], 1)
        page, _ = self.invoke("codex", session="shared")
        self.assertEqual([r["text"] for r in page], ["kept"])

    def test_pasted_text_search_scope_and_lossless_paging(self):
        first = self.attachment("earlier rule")
        withdrawn = self.attachment("withdrawn rule")
        latest = self.attachment("限定蓝色车道\n禁止临时借道")
        self.codex(self.archive, "dual", event(self.paste(first), OLD), event(self.paste(withdrawn)))
        self.revision("dual", "second", "dual", 2, event(self.paste(latest, latest)))
        rows, _ = self.invoke("codex")
        self.assertEqual((rows[0]["messages"], rows[0]["attachments"]), (2, 2))
        self.assertNotIn("蓝色", str(rows))
        self.assertEqual(self.invoke("codex", "--query", "withdrawn")[0], [])
        self.assertEqual(self.invoke("codex", "--since", NEW)[0][0]["attachments"], 1)
        args = ["--query", "蓝色", "--limit", "4"]
        rows, _ = self.invoke("codex", *args)
        self.assertEqual((rows[0]["messages"], rows[0]["attachments"]), (0, 1))
        pieces, offset = [], 0
        while offset is not None:
            page, status = self.invoke("codex", *args, "--offset", str(offset), session="dual")
            pieces.extend(page)
            offset = status["next_offset"]
        self.assertEqual("".join(p["text"] for p in pieces), latest.read_text(encoding="utf-8"))
        self.assertEqual({(p["role"], p["segment"], p["line"]) for p in pieces},
                         {("attachment", "second", 2)})

    def test_only_user_attachments_in_store_and_scope_are_opened(self):
        external = self.store / "outside.txt"
        external.write_text("must not appear")
        linked = self.attachment("old")
        linked.unlink()
        linked.symlink_to(external)
        missing = linked.with_name("missing.md")
        untrusted = self.paste(self.attachment("must not appear"))
        self.codex(self.active, "scope", event(self.paste(external, linked, missing)),
                   event(untrusted, kind="agent_message"), event("quoted " + untrusted),
                   {"type": "turn_context", "payload": {"cwd": OTHER}}, event(untrusted))
        self.codex(self.active, "worker", event(untrusted), thread_source="subagent")
        for key in ("scope", "worker"):
            rows, summary = self.invoke("codex", session=key)
            self.assertNotIn("must not appear", str(rows))
            if key == "scope":
                self.assertEqual(summary["gaps"]["attachment_needs_review"], 1)
                self.assertEqual(summary["gaps"]["attachment_unavailable"], 2)

    def test_claude_inline_documents_and_unresolved_paste(self):
        key = str(uuid4())
        self.write(self.claude / f"{key}.jsonl", claude('<pasted_content id="1">inline</pasted_content>'),
                   claude([{"type": "document", "source": {"type": "text", "data": "requirements"}},
                           {"type": "document", "source": {"type": "base64", "data": "ignored"}}]),
                   claude("[Pasted text #2 +123 lines]"))
        page, status = self.invoke("claude", session=key)
        self.assertEqual([r["role"] for r in page], ["user", "attachment", "user"])
        self.assertEqual(page[1]["text"], "requirements")
        self.assertEqual(status["gaps"], {"attachment_needs_review": 1, "unresolved_paste": 1})
        self.assertEqual(self.invoke("claude", "--query", "requirements")[0][0]["attachments"], 1)

    def test_codex_archive_pagination_and_scope(self):
        self.codex(self.active, "a", event("outside"), cwd=OTHER)
        self.codex(self.active, "b", event("current"), cwd=PROJECT + "/web")
        self.codex(self.archive, "c", event("historical"), cwd="/work/feature")
        args = ["--project", "/work/feature", "--limit", "1"]
        page, status = self.invoke("codex", *args)
        self.assertEqual([(r["session"], r["archived"]) for r in page], [("b", False)])
        self.assertNotIn("current", str(page))
        page, status = self.invoke("codex", *args, "--offset", str(status["next_offset"]))
        self.assertEqual([(r["session"], r["archived"]) for r in page], [("c", True)])
        self.assertIsNone(status["next_offset"])
        self.assertEqual(self.invoke("codex", session="a")[0], [])
        self.assertEqual(self.invoke("codex", session="c")[0], [])
        messages, _ = self.invoke("codex", "--project", "/work/feature", session="c")
        self.assertEqual(messages[0]["text"], "historical")

    def test_incremental_query_checks_new_messages_in_old_session(self):
        self.codex(self.archive, "id", event("old", OLD), event("Äpple"),
                   event("apple", "2026-02-01T11:00:00Z"), event("unplaced", None))
        args = ["--since", "2026-02-01T11:00:00+01:00", "--until", "2026-02-01T11:00:00Z"]
        rows, _ = self.invoke("codex", *args)
        self.assertEqual(rows[0]["messages"], 1)
        self.assertEqual(rows[0]["issues"]["undated_message"], 1)
        page, _ = self.invoke("codex", *args, "--query", "äpp", session="id")
        self.assertEqual([r["text"] for r in page], ["Äpple"])

    def test_codex_message_formats_and_fork(self):
        def completed(kind, text):
            item = {"type": kind, "content": [{"type": "Text" if kind == "AgentMessage" else "text", "text": text}]}
            return {"type": "event_msg", "payload": {"type": "item_completed", "item": item}}

        def model_input(text):
            return {"type": "response_item", "payload": {"type": "message", "role": "user",
                    "content": [{"type": "input_text", "text": text}]}}

        self.codex(self.archive, "fork", model_input("context"), model_input("ask"), event("ask"),
                   event("reply", kind="agent_message"), completed("UserMessage", "ask"),
                   completed("AgentMessage", "next"), completed("Reasoning", "excluded"),
                   {"type": "response_item", "payload": {"type": "function_call_output", "output": "excluded"}},
                   {"type": "turn_context", "payload": {"cwd": OTHER}}, event("outside"),
                   forked_from_id="root", parent_thread_id="root", thread_source="tui_side_chat")
        records, _ = self.invoke("codex")
        self.assertEqual(records[0]["fork"], "root")
        page, status = self.invoke("codex", session="fork")
        self.assertEqual([(r["role"], r["text"]) for r in page],
                         [("unverified-input", "context"), ("user", "ask"), ("assistant", "reply"),
                          ("user", "ask"), ("assistant", "next")])
        self.assertEqual(status["gaps"]["out_of_scope_context"], 1)

    def test_codex_children_and_internal_tasks_are_not_user_decisions(self):
        self.codex(self.active, "root", event("decide"))
        self.codex(self.archive, "worker", event("instruction"), session_id="root",
                   source={"subagent": {"thread_spawn": {"parent_thread_id": "root"}}})
        self.codex(self.active, "system", event("summarize"), thread_source="memory_consolidation")
        rows, _ = self.invoke("codex")
        self.assertEqual({r["session"]: r["parent"] for r in rows},
                         {"root": None, "worker": "root", "system": None})
        for key in ("worker", "system"):
            page, _ = self.invoke("codex", session=key)
            self.assertEqual(page[0]["role"], "agent-input")

    def test_claude_includes_retained_transcripts_without_active_index(self):
        key, other = str(uuid4()), str(uuid4())
        msg = claude("确认了")
        self.write(self.claude / f"{key}.jsonl", {"type": "file-history-snapshot"}, msg, msg,
                   claude("automatic", isMeta=True), claude("summary", isCompactSummary=True),
                   claude([{"type": "tool_result", "content": "not a decision"}]),
                   claude([{"type": "thinking", "thinking": "private"}, {"type": "text", "text": "OK"}],
                          type="assistant"))
        self.write(self.claude / f"{key}.orphaned-123-old.jsonl", claude("obsolete"))
        self.write(self.claude / f"{other}.jsonl", claude("unrelated", cwd=OTHER))
        agents = self.claude / key / "subagents"
        agents.mkdir(parents=True)
        self.write(agents / "agent-test.jsonl", claude("delegated", sessionId=key))
        rows, status = self.invoke("claude")
        self.assertEqual(status["listed"], {"unknown": 2})
        self.assertEqual({r["session"]: r["parent"] for r in rows}, {key: None, "agent-test": key})
        page, status = self.invoke("claude", session=key)
        self.assertEqual([r["text"] for r in page], ["确认了", "OK"])
        self.assertEqual(status["gaps"]["compact_summary_skipped"], 1)
        self.assertEqual(self.invoke("claude", session="agent-test")[0][0]["role"], "agent-input")

    def test_claude_project_switches_only_emit_matching_turns(self):
        for start, end in [(OTHER, PROJECT), (PROJECT, OTHER)]:
            key = str(uuid4())
            self.write(self.claude / f"{key}.jsonl", claude(start, cwd=start),
                       {"type": "relocated", "relocatedCwd": end}, claude(end, cwd=end))
            page, _ = self.invoke("claude", session=key)
            self.assertEqual([r["text"] for r in page], [PROJECT])

    def test_explicit_session_checks_intermediate_directories(self):
        key = str(uuid4())
        self.write(self.claude / f"{key}.jsonl", claude("before", cwd=OTHER), claude("here"),
                   claude("after", cwd=OTHER))
        self.codex(self.archive, key, event("before"),
                   {"type": "turn_context", "payload": {"cwd": PROJECT}}, event("here"),
                   {"type": "turn_context", "payload": {"cwd": OTHER}}, event("after"), cwd=OTHER)
        for source in ("claude", "codex"):
            self.assertEqual(self.invoke(source)[0], [])
            page, _ = self.invoke(source, session=key)
            self.assertEqual([r["text"] for r in page], ["here"])

    def test_newest_copy_and_lossless_multi_page_unicode(self):
        key = str(uuid4())
        older = self.claude / f"{key}.jsonl"
        self.write(older, claude("old"))
        os.utime(older, (1, 1))
        newer = self.store / "projects/another" / older.name
        newer.parent.mkdir()
        self.write(newer, claude("a中😊bcd"), claude("尾段"))
        offset, parts = 0, []
        while offset is not None:
            rows, summary = self.invoke("claude", "--limit", "3", "--offset", str(offset), session=key)
            parts.extend((r["line"], r["start"], r["text"]) for r in rows)
            offset = summary["next_offset"]
        self.assertEqual(parts, [(1, 0, "a中😊"), (1, 3, "bcd"), (2, 0, "尾段")])
        self.assertEqual(summary["gaps"]["duplicate_files"], 1)

    def test_read_only_and_reports_partial_coverage(self):
        self.archive.rmdir()
        path = self.codex(self.active, "valid", event("keep"))
        with path.open("ab") as stream:
            stream.write(b'{"unfinished":')
        self.write(self.active / "rollout-invalid.jsonl", event("missing metadata"))

        def snapshot():
            return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                    for p in self.store.rglob("*")}

        before = snapshot()
        sessions, status = self.invoke("codex")
        self.assertEqual(sessions[0]["issues"]["invalid_record"], 1)
        self.assertEqual(status["gaps"], {"missing_metadata": 1, "archived_sessions_missing": 1})
        rows, status = self.invoke("codex", session="valid")
        self.assertEqual([r["text"] for r in rows], ["keep"])
        self.assertNotIn("missing_metadata", status["gaps"])
        self.assertEqual(snapshot(), before)

    def test_codex_compression_or_explicit_gap(self):
        path = self.codex(self.archive, "cold", event("archived text"))
        cold = path.with_suffix(".jsonl.zst")
        cold.write_bytes(b"not zstd")
        self.assertFalse(self.invoke("codex")[1]["gaps"])  # Plain sibling wins.
        try:
            from compression import zstd
        except ImportError:
            path.unlink()
            self.assertEqual(self.invoke("codex")[1]["gaps"]["zstd_unavailable"], 1)
        else:
            cold.write_bytes(zstd.compress(path.read_bytes()))
            path.unlink()
            rows, status = self.invoke("codex", session="cold")
            self.assertEqual(rows[0]["text"], "archived text")
            self.assertEqual(status["listed"], {"archived": 1})


if __name__ == "__main__":
    unittest.main()
