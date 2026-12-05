from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from t3_launcher.cli import (
    CommandOutput,
    DEV_DEFAULT_MODEL,
    DEV_DEFAULT_PROVIDER,
    QUICK_TITLE,
    T3Config,
    clean_env,
    derive_thread_state,
    ensure_quick_project,
    send_message,
    show_thread,
    start_quick,
    start_thread,
)


class FakeRunner:
    def __init__(self, responses: list[CommandOutput]):
        self.responses = list(responses)
        self.calls: list[tuple[list[str], str | None, dict[str, str]]] = []

    def __call__(self, argv, stdin_text, env):
        self.calls.append((list(argv), stdin_text, dict(env)))
        return self.responses.pop(0)


class TestT3CliWrapper(unittest.TestCase):
    def test_clean_env_strips_t3code_vars(self):
        env = {
            "PATH": "/usr/bin",
            "T3CODE_HOME": "/home/anna/.t3",
            "T3CODE_SERVER_URL": "http://localhost:9999",
            "HOME": "/home/anna",
        }
        cleaned = clean_env(env)
        self.assertEqual(cleaned, {"PATH": "/usr/bin", "HOME": "/home/anna"})

    def test_start_thread_completed_with_worktree(self):
        cfg = T3Config(bin_path=Path("/fake/t3"), base_dir=Path("/fake/base"))
        payload = {
            "threadId": "mcp:123",
            "runId": "run:1",
            "status": "completed",
            "reply": "4",
            "error": None,
        }
        runner = FakeRunner([CommandOutput(0, json.dumps(payload) + "\n", "")])

        res = start_thread("/proj", "2+2?", worktree="abc123", config=cfg, runner=runner)

        self.assertEqual(res.outcome, "completed")
        self.assertEqual(res.exit_code, 0)
        self.assertEqual(res.thread_id, "mcp:123")
        self.assertEqual(res.reply, "4")
        argv, stdin_text, _ = runner.calls[0]
        self.assertEqual(
            argv,
            [
                "/fake/t3",
                "thread",
                "start",
                "--base-dir",
                "/fake/base",
                "--json",
                "--generate-title",
                "--provider",
                DEV_DEFAULT_PROVIDER,
                "--model",
                DEV_DEFAULT_MODEL,
                "--worktree",
                "abc123",
                "--wait",
                "/proj",
                "-",
            ],
        )
        self.assertEqual(stdin_text, "2+2?")

    def test_start_thread_needs_you_exit_2(self):
        cfg = T3Config(bin_path=Path("/fake/t3"), base_dir=Path("/fake/base"))
        payload = {
            "threadId": "mcp:456",
            "runId": "run:2",
            "status": "waiting",
            "reply": None,
            "error": None,
        }
        runner = FakeRunner([CommandOutput(2, json.dumps(payload), "Waiting for user")])

        res = start_thread("/proj", "Ask me", config=cfg, runner=runner)

        self.assertEqual(res.outcome, "needs_you")
        self.assertEqual(res.exit_code, 2)
        self.assertEqual(res.thread_id, "mcp:456")

    def test_start_thread_server_unreachable(self):
        cfg = T3Config(bin_path=Path("/fake/t3"), base_dir=Path("/fake/base"))
        runner = FakeRunner([CommandOutput(1, "", "DesktopAppUnreachableError: connect ECONNREFUSED")])

        res = start_thread("/proj", "Hi", config=cfg, runner=runner)

        self.assertEqual(res.outcome, "server_unreachable")
        self.assertEqual(res.exit_code, 1)
        self.assertTrue(res.server_unreachable)

    def test_send_message_no_wait(self):
        cfg = T3Config(bin_path=Path("/fake/t3"), base_dir=Path("/fake/base"))
        payload = {"threadId": "mcp:123", "runId": "run:3"}
        runner = FakeRunner([CommandOutput(0, json.dumps(payload), "")])

        res = send_message("mcp:123", "Follow up", wait=False, config=cfg, runner=runner)

        self.assertEqual(res.outcome, "started")
        self.assertEqual(res.exit_code, 0)
        argv, stdin_text, _ = runner.calls[0]
        self.assertNotIn("--wait", argv)
        self.assertEqual(stdin_text, "Follow up")

    def test_derive_thread_state_step1_rules(self):
        self.assertEqual(derive_thread_state({"status": "running", "pendingRequestCount": 0}), "running")
        self.assertEqual(derive_thread_state({"status": "running", "pendingRequestCount": 1}), "needs_you")
        self.assertEqual(
            derive_thread_state(
                {"status": "waiting", "pendingRequestCount": 0, "pendingBackgroundTasks": ["bg-1"]}
            ),
            "running",
        )
        self.assertEqual(derive_thread_state({"status": "completed", "pendingRequestCount": 0}), "completed")
        self.assertEqual(derive_thread_state({"status": "interrupted", "pendingRequestCount": 0}), "interrupted")

    def test_show_thread_parses_state_and_messages(self):
        cfg = T3Config(bin_path=Path("/fake/t3"), base_dir=Path("/fake/base"))
        payload = {
            "thread": {"id": "mcp:123", "title": "Quick math", "status": "completed", "pendingRequestCount": 0},
            "messages": [{"role": "assistant", "text": "4"}],
            "error": None,
        }
        runner = FakeRunner([CommandOutput(0, json.dumps(payload), "")])

        res = show_thread("mcp:123", messages=2, config=cfg, runner=runner)

        self.assertEqual(res.outcome, "ok")
        self.assertEqual(res.state, "completed")
        self.assertEqual(res.title, "Quick math")
        self.assertEqual(len(res.messages or []), 1)

    def test_ensure_quick_project_creates_dir_instructions_and_registers(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = T3Config(
                bin_path=Path("/fake/t3"),
                base_dir=tmp_path / "t3-base",
                quick_dir=tmp_path / "quick",
            )
            runner = FakeRunner([CommandOutput(0, "Added project\n", "")])

            res = ensure_quick_project(cfg, runner=runner)

            self.assertTrue(res.ok)
            self.assertTrue(res.created_dir)
            self.assertTrue(res.created_instructions)
            self.assertTrue(res.registered)
            self.assertTrue((cfg.quick_dir / "AGENTS.md").is_file())
            self.assertTrue((cfg.quick_dir / "CLAUDE.md").is_symlink())
            self.assertFalse((cfg.quick_dir / ".git").exists())
            argv, _, _ = runner.calls[0]
            self.assertEqual(
                argv,
                ["/fake/t3", "project", "add", "--base-dir", str(cfg.base_dir), str(cfg.quick_dir), "--title", QUICK_TITLE],
            )

    def test_ensure_quick_project_skips_add_when_in_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            base_dir = tmp_path / "t3-base"
            quick_dir = tmp_path / "quick"
            quick_dir.mkdir()
            (base_dir / "userdata").mkdir(parents=True)
            db = base_dir / "userdata" / "statev2.sqlite"
            con = sqlite3.connect(db)
            con.execute(
                "CREATE TABLE projection_projects (workspace_root TEXT, deleted_at TEXT, archived_at TEXT)"
            )
            con.execute(
                "INSERT INTO projection_projects VALUES (?, NULL, NULL)",
                (str(quick_dir.resolve()),),
            )
            con.commit()
            con.close()

            cfg = T3Config(bin_path=Path("/fake/t3"), base_dir=base_dir, quick_dir=quick_dir)
            runner = FakeRunner([])

            res = ensure_quick_project(cfg, runner=runner)

            self.assertTrue(res.ok)
            self.assertFalse(res.registered)
            self.assertEqual(runner.calls, [])

    def test_start_quick_runs_ensure_then_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = T3Config(
                bin_path=Path("/fake/t3"),
                base_dir=tmp_path / "t3-base",
                quick_dir=tmp_path / "quick",
            )
            payload = {"threadId": "mcp:789", "runId": "run:9", "status": "completed", "reply": "Hi", "error": None}
            runner = FakeRunner(
                [
                    CommandOutput(0, "Added project\n", ""),
                    CommandOutput(0, json.dumps(payload), ""),
                ]
            )

            res = start_quick("Say hi", config=cfg, runner=runner)

            self.assertEqual(res.outcome, "completed")
            self.assertEqual(res.thread_id, "mcp:789")
            self.assertEqual(len(runner.calls), 2)
            self.assertNotIn("--worktree", runner.calls[1][0])
            self.assertIn("--provider", runner.calls[1][0])
            self.assertIn(DEV_DEFAULT_PROVIDER, runner.calls[1][0])
            self.assertIn("--model", runner.calls[1][0])
            self.assertIn(DEV_DEFAULT_MODEL, runner.calls[1][0])

    def test_config_from_env_defaults_and_clearing_dev_model(self):
        default_cfg = T3Config.from_env({})
        self.assertEqual(default_cfg.provider, DEV_DEFAULT_PROVIDER)
        self.assertEqual(default_cfg.model, DEV_DEFAULT_MODEL)

        cleared_cfg = T3Config.from_env({"T3_LAUNCHER_PROVIDER": "", "T3_LAUNCHER_MODEL": ""})
        self.assertIsNone(cleared_cfg.provider)
        self.assertIsNone(cleared_cfg.model)

        payload = {"threadId": "mcp:999", "runId": "run:10", "status": "completed", "reply": "ok", "error": None}
        runner = FakeRunner([CommandOutput(0, json.dumps(payload), "")])
        start_thread("/proj", "Hi", config=cleared_cfg, runner=runner)
        argv = runner.calls[0][0]
        self.assertNotIn("--provider", argv)
        self.assertNotIn("--model", argv)

    def test_start_thread_rejects_provider_without_model(self):
        cfg = T3Config(bin_path=Path("/fake/t3"), base_dir=Path("/fake/base"), provider="opencode", model=None)
        runner = FakeRunner([])
        with self.assertRaises(ValueError):
            start_thread("/proj", "Hi", config=cfg, runner=runner)


if __name__ == "__main__":
    unittest.main()
