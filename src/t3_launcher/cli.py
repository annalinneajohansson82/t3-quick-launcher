"""Wrapper around the local T3 Desktop CLI.

Always invokes the Desktop binary with an explicit --base-dir and strips
inherited T3CODE_* environment variables so calls never drift to ~/.t3.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from typing import Callable, Mapping, Sequence

DEFAULT_T3_BIN = Path.home() / ".t3-desktop" / "bin" / "t3"
DEFAULT_BASE_DIR = Path.home() / ".t3-desktop"
DEFAULT_QUICK_DIR = Path.home() / "Projects" / "quick"
# Temporary development default to avoid burning paid tokens while testing.
# Clear T3_LAUNCHER_PROVIDER and T3_LAUNCHER_MODEL (or set both to None) to
# fall back to the project/T3 default model.
DEV_DEFAULT_PROVIDER = "opencode"
DEV_DEFAULT_MODEL = "opencode/nemotron-3.5-lightning-free"
QUICK_TITLE = "Quick"
QUICK_INSTRUCTIONS = (
    "# Quick\n\n"
    "Answer briefly and directly. Lead with the answer in a few lines or a "
    "short list, and expand only when asked.\n"
)

UNREACHABLE_MARKERS = (
    "desktopappunreachableerror",
    "econnrefused",
    "connection refused",
    "could not connect",
    "failed to connect",
    "server is not running",
    "not running",
    "unreachable",
)


def _env_opt(source: Mapping[str, str], key: str, default: str | None) -> str | None:
    if key not in source:
        return default
    value = source[key].strip()
    return value or None


@dataclass(frozen=True)
class T3Config:
    bin_path: Path = DEFAULT_T3_BIN
    base_dir: Path = DEFAULT_BASE_DIR
    quick_dir: Path = DEFAULT_QUICK_DIR
    provider: str | None = DEV_DEFAULT_PROVIDER
    model: str | None = DEV_DEFAULT_MODEL

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "T3Config":
        source = os.environ if env is None else env
        return cls(
            bin_path=Path(source.get("T3_LAUNCHER_BIN", str(DEFAULT_T3_BIN))).expanduser(),
            base_dir=Path(source.get("T3_LAUNCHER_BASE_DIR", str(DEFAULT_BASE_DIR))).expanduser(),
            quick_dir=Path(source.get("T3_LAUNCHER_QUICK_DIR", str(DEFAULT_QUICK_DIR))).expanduser(),
            provider=_env_opt(source, "T3_LAUNCHER_PROVIDER", DEV_DEFAULT_PROVIDER),
            model=_env_opt(source, "T3_LAUNCHER_MODEL", DEV_DEFAULT_MODEL),
        )


@dataclass(frozen=True)
class CommandOutput:
    returncode: int
    stdout: str
    stderr: str


Runner = Callable[[Sequence[str], str | None, Mapping[str, str]], CommandOutput]


@dataclass(frozen=True)
class RunResult:
    outcome: str
    exit_code: int
    thread_id: str | None = None
    project_id: str | None = None
    run_id: str | None = None
    status: str | None = None
    reply: str | None = None
    error: str | None = None
    server_unreachable: bool = False
    raw_stdout: str = ""
    raw_stderr: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ShowResult:
    outcome: str
    exit_code: int
    thread_id: str | None = None
    state: str | None = None
    title: str | None = None
    thread: dict[str, object] | None = None
    messages: list[dict[str, object]] | None = None
    error: str | None = None
    server_unreachable: bool = False
    raw_stdout: str = ""
    raw_stderr: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class QuickProjectResult:
    ok: bool
    path: str
    created_dir: bool = False
    created_instructions: bool = False
    registered: bool = False
    error: str | None = None
    server_unreachable: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def clean_env(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return a copy of env without any T3CODE_* variables."""
    source = os.environ if env is None else env
    return {k: v for k, v in source.items() if not k.startswith("T3CODE_")}


def default_runner(
    argv: Sequence[str],
    stdin_text: str | None,
    env: Mapping[str, str],
) -> CommandOutput:
    try:
        proc = subprocess.run(
            list(argv),
            input=stdin_text,
            text=True,
            capture_output=True,
            env=dict(env),
            check=False,
        )
    except FileNotFoundError as exc:
        return CommandOutput(returncode=127, stdout="", stderr=str(exc))
    return CommandOutput(
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
    )


def is_server_unreachable(stderr: str, stdout: str = "") -> bool:
    haystack = f"{stderr}\n{stdout}".lower()
    return any(marker in haystack for marker in UNREACHABLE_MARKERS)


def _parse_json_object(stdout: str) -> dict[str, object] | None:
    stripped = stdout.strip()
    if not stripped:
        return None
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    for line in reversed(stripped.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            parsed = json.loads(line)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue
    return None


def _base_cmd(config: T3Config, *subcommand: str) -> list[str]:
    return [str(config.bin_path), *subcommand, "--base-dir", str(config.base_dir)]


def _parse_run_output(output: CommandOutput, *, waited: bool) -> RunResult:
    data = _parse_json_object(output.stdout)
    unreachable = output.returncode != 0 and is_server_unreachable(output.stderr, output.stdout)

    thread_id = _opt_str(data, "threadId")
    project_id = _opt_str(data, "projectId")
    run_id = _opt_str(data, "runId")
    status = _opt_str(data, "status")
    reply = _opt_str(data, "reply")
    json_error = _opt_str(data, "error")

    if output.returncode == 0:
        outcome = "completed" if waited else "started"
        return RunResult(
            outcome=outcome,
            exit_code=0,
            thread_id=thread_id,
            project_id=project_id,
            run_id=run_id,
            status=status,
            reply=reply,
            error=json_error,
            server_unreachable=False,
            raw_stdout=output.stdout,
            raw_stderr=output.stderr,
        )

    if output.returncode == 2:
        return RunResult(
            outcome="needs_you",
            exit_code=2,
            thread_id=thread_id,
            project_id=project_id,
            run_id=run_id,
            status=status or "waiting",
            reply=reply,
            error=json_error,
            server_unreachable=False,
            raw_stdout=output.stdout,
            raw_stderr=output.stderr,
        )

    error_text = json_error or output.stderr.strip() or output.stdout.strip() or f"t3 exited with code {output.returncode}"
    return RunResult(
        outcome="server_unreachable" if unreachable else "failed",
        exit_code=1,
        thread_id=thread_id,
        project_id=project_id,
        run_id=run_id,
        status=status,
        reply=reply,
        error=error_text,
        server_unreachable=unreachable,
        raw_stdout=output.stdout,
        raw_stderr=output.stderr,
    )


def _opt_str(data: dict[str, object] | None, key: str) -> str | None:
    if not data:
        return None
    val = data.get(key)
    return val if isinstance(val, str) else None


def derive_thread_state(thread: Mapping[str, object] | None) -> str:
    """Derive launcher thread state from `t3 thread show --json` thread object.

    Step 1 verified that `thread.status == "waiting"` with `pendingRequestCount == 0`
    means background work is still running, not "needs you". `pendingRequestCount`
    is the authoritative signal for "needs you".
    """
    if not thread:
        return "failed"
    pending_requests = thread.get("pendingRequestCount")
    if isinstance(pending_requests, int) and pending_requests > 0:
        return "needs_you"
    status = thread.get("status")
    if status in ("running", "waiting"):
        return "running"
    if status == "completed":
        return "completed"
    if status == "interrupted":
        return "interrupted"
    if isinstance(status, str) and status:
        return status
    return "failed"


def _quick_project_exists_in_db(config: T3Config) -> bool | None:
    """Return True/False if statev2.sqlite can be checked, or None on error."""
    db_path = config.base_dir / "userdata" / "statev2.sqlite"
    if not db_path.is_file():
        return None
    target = str(config.quick_dir.resolve())
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            row = con.execute(
                """
                SELECT 1
                FROM projection_projects
                WHERE workspace_root = ?
                  AND deleted_at IS NULL
                  AND archived_at IS NULL
                LIMIT 1
                """,
                (target,),
            ).fetchone()
            return row is not None
        finally:
            con.close()
    except sqlite3.Error:
        return None


def ensure_quick_project(
    config: T3Config | None = None,
    runner: Runner = default_runner,
) -> QuickProjectResult:
    """Create ~/Projects/quick (non-git, brief-answer instructions) and register it in T3."""
    cfg = config or T3Config.from_env()
    quick_dir = cfg.quick_dir.expanduser()

    created_dir = not quick_dir.exists()
    quick_dir.mkdir(parents=True, exist_ok=True)

    created_instructions = False
    agents_md = quick_dir / "AGENTS.md"
    if not agents_md.exists():
        agents_md.write_text(QUICK_INSTRUCTIONS, encoding="utf-8")
        created_instructions = True

    claude_md = quick_dir / "CLAUDE.md"
    if not claude_md.exists() and not claude_md.is_symlink():
        claude_md.symlink_to("AGENTS.md")

    exists_in_db = _quick_project_exists_in_db(cfg)
    if exists_in_db is True:
        return QuickProjectResult(
            ok=True,
            path=str(quick_dir),
            created_dir=created_dir,
            created_instructions=created_instructions,
            registered=False,
        )

    argv = _base_cmd(cfg, "project", "add") + [str(quick_dir), "--title", QUICK_TITLE]
    output = runner(argv, None, clean_env())
    if output.returncode == 0:
        return QuickProjectResult(
            ok=True,
            path=str(quick_dir),
            created_dir=created_dir,
            created_instructions=created_instructions,
            registered=True,
        )

    combined = f"{output.stderr}\n{output.stdout}".lower()
    if "already exists" in combined:
        return QuickProjectResult(
            ok=True,
            path=str(quick_dir),
            created_dir=created_dir,
            created_instructions=created_instructions,
            registered=False,
        )

    unreachable = is_server_unreachable(output.stderr, output.stdout)
    error_text = output.stderr.strip() or output.stdout.strip() or f"t3 project add exited with code {output.returncode}"
    return QuickProjectResult(
        ok=False,
        path=str(quick_dir),
        created_dir=created_dir,
        created_instructions=created_instructions,
        registered=False,
        error=error_text,
        server_unreachable=unreachable,
    )


def start_thread(
    project: str | Path,
    message: str,
    *,
    worktree: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    wait: bool = True,
    generate_title: bool = True,
    config: T3Config | None = None,
    runner: Runner = default_runner,
) -> RunResult:
    """Start a new thread in `project`."""
    cfg = config or T3Config.from_env()
    effective_provider = cfg.provider if provider is None else (provider or None)
    effective_model = cfg.model if model is None else (model or None)
    if effective_provider and not effective_model:
        raise ValueError("provider requires model to be set")

    argv = _base_cmd(cfg, "thread", "start") + ["--json"]
    if generate_title:
        argv.append("--generate-title")
    if effective_provider:
        argv.extend(["--provider", effective_provider])
    if effective_model:
        argv.extend(["--model", effective_model])
    if worktree:
        argv.extend(["--worktree", worktree])
    if wait:
        argv.append("--wait")
    argv.extend([str(project), "-"])
    output = runner(argv, message, clean_env())
    return _parse_run_output(output, waited=wait)


def send_message(
    thread_id: str,
    message: str,
    *,
    wait: bool = True,
    config: T3Config | None = None,
    runner: Runner = default_runner,
) -> RunResult:
    """Send a follow-up message to an existing thread."""
    cfg = config or T3Config.from_env()
    argv = _base_cmd(cfg, "thread", "send") + ["--json"]
    if wait:
        argv.append("--wait")
    argv.extend([thread_id, "-"])
    output = runner(argv, message, clean_env())
    return _parse_run_output(output, waited=wait)


def show_thread(
    thread_id: str,
    *,
    messages: int | None = None,
    config: T3Config | None = None,
    runner: Runner = default_runner,
) -> ShowResult:
    """Inspect a thread's state and latest messages."""
    cfg = config or T3Config.from_env()
    argv = _base_cmd(cfg, "thread", "show") + ["--json"]
    if messages is not None:
        argv.extend(["--messages", str(messages)])
    argv.append(thread_id)
    output = runner(argv, None, clean_env())
    data = _parse_json_object(output.stdout)
    unreachable = output.returncode != 0 and is_server_unreachable(output.stderr, output.stdout)

    if output.returncode != 0 or data is None:
        error_text = (
            _opt_str(data, "error")
            or output.stderr.strip()
            or output.stdout.strip()
            or f"t3 thread show exited with code {output.returncode}"
        )
        return ShowResult(
            outcome="server_unreachable" if unreachable else "failed",
            exit_code=1,
            thread_id=thread_id,
            state="failed",
            error=error_text,
            server_unreachable=unreachable,
            raw_stdout=output.stdout,
            raw_stderr=output.stderr,
        )

    thread_obj = data.get("thread") if isinstance(data.get("thread"), dict) else None
    msg_list = data.get("messages") if isinstance(data.get("messages"), list) else []
    state = derive_thread_state(thread_obj)
    title = _opt_str(thread_obj, "title")
    parsed_thread_id = _opt_str(thread_obj, "id") or _opt_str(thread_obj, "threadId") or thread_id
    return ShowResult(
        outcome="ok",
        exit_code=0,
        thread_id=parsed_thread_id,
        state=state,
        title=title,
        thread=thread_obj,
        messages=msg_list,
        error=_opt_str(data, "error"),
        server_unreachable=False,
        raw_stdout=output.stdout,
        raw_stderr=output.stderr,
    )


def start_quick(
    message: str,
    *,
    provider: str | None = None,
    model: str | None = None,
    wait: bool = True,
    generate_title: bool = True,
    config: T3Config | None = None,
    runner: Runner = default_runner,
) -> RunResult:
    """Ensure the Quick project exists, then start a thread in it (never a worktree)."""
    cfg = config or T3Config.from_env()
    quick = ensure_quick_project(cfg, runner=runner)
    if not quick.ok:
        return RunResult(
            outcome="server_unreachable" if quick.server_unreachable else "failed",
            exit_code=1,
            error=quick.error,
            server_unreachable=quick.server_unreachable,
        )
    return start_thread(
        quick.path,
        message,
        worktree=None,
        provider=provider,
        model=model,
        wait=wait,
        generate_title=generate_title,
        config=cfg,
        runner=runner,
    )
