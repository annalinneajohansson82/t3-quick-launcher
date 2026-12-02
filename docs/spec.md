# t3-quick-launcher: v1 spec

Status: design confirmed 2026-12-02. Not built yet.

## Purpose

A Quickshell pop-up for T3 Code that handles both quick answers and fire-and-forget tasks.

- **User:** one person.
- **Machine:** `tinydell`, KDE Plasma on Wayland.
- **Server:** the local T3 Desktop server.

## Use

| Action | Result |
|---|---|
| `Meta+Space` | Opens the pop-up |
| `Enter` | Sends, waits, shows the reply |
| `Ctrl+Enter` | Sends and closes. Applies to new prompts and follow-ups |
| `Enter` on a reply screen | Sends a follow-up to the same thread |
| `Shift+Enter` | New line |
| `Ctrl+N` | New prompt |
| `Tab` | Autocompletes an `@name` |
| `Escape` | Closes. Runs continue and unsent text is kept |

### Reopening

1. If a run you waited on is still running, or its reply is unread, the pop-up shows it. Only the latest such run returns.
2. Otherwise it opens on a new prompt, with any unsent text.

Runs sent with `Ctrl+Enter` do not return to the pop-up. They only notify.

## Routing

| Input | Destination |
|---|---|
| Plain text | The **Quick** project, run in its own folder |
| `@name` at the start, git project | That project, in a new worktree from the last commit |
| `@name` at the start, non-git folder | That project's folder |
| Unknown `@name` | Sending is blocked |

- Every T3 project gets an `@name`, scratch projects included. A scratch project is one whose folder is inside `~/.t3-desktop/scratch/`.
- Recently used projects are suggested first.
- Duplicate names get a suffix such as `-2`.
- A worktree does not contain uncommitted changes.

### Quick project

- Folder: `~/Projects/quick`.
- Created on first run.
- Instructed to answer briefly.
- Never uses a worktree.

## Runs

| Topic | Behaviour |
|---|---|
| **Model** | The project's default, otherwise the T3 default (`claude-sonnet-5-5` on 2026-12-02) |
| **Title** | Generated from the message |
| **Reply** | Appears all at once, as formatted and scrollable Markdown, with a Copy button |
| **Parallel runs** | Allowed |
| **Approvals and questions** | The pop-up says "needs you". You answer in T3 |
| **Open in T3** | Opens the project. The pop-up shows the thread title so you can find it |
| **Notifications** | Finished, failed or "needs you", for runs you are not viewing in the pop-up. Clicking offers "Open in T3" |

## Failures

| Failure | Behaviour |
|---|---|
| T3 is not running | Shows an error, keeps the text, offers "Start T3" |
| The project list cannot be read | `@` shows an error. Quick keeps working if the CLI still does |
| `@name` is unknown | Sending is blocked and the text stays |

## Technical design

### Components

| Part | Choice |
|---|---|
| **UI** | Quickshell, using `wlr-layer-shell` |
| **Process** | Starts at login and stays running. The shortcut tells it to open |
| **Backend** | The `t3` CLI against the Desktop server |
| **Project list** | T3's database, read-only, read each time the pop-up opens |
| **Voice** | Handy types into the input box. You review, then send |

### Choosing the right T3

`tinydell` runs two T3 servers: Desktop (`~/.t3-desktop`) and a background service (`~/.t3`).

- Call `~/.t3-desktop/bin/t3` and pass `--base-dir ~/.t3-desktop` every time. Do not rely on `T3CODE_HOME` being set at login.
- `~/.local/bin/t3` was an older build on 2026-12-02 and printed a database migration warning when pointed at the Desktop data.

### CLI calls

| Need | Command |
|---|---|
| New thread | `t3 thread start <project> <message> --generate-title --wait` |
| New thread in a worktree | Add `--worktree <last commit>` |
| Follow-up | `t3 thread send <thread> <message> --wait` |
| Thread state and messages | `t3 thread show <thread> --json` |
| Create Quick | `t3 project add ~/Projects/quick --title Quick` |
| Open in T3 | `t3 app <project folder>` |

With `--wait`, exit code 1 means the run failed and 2 means it waits for an answer.

### Project list

- Source: `~/.t3-desktop/userdata/statev2.sqlite`, table `projection_projects`.
- Columns of interest: `project_id`, `title`, `workspace_root`, `default_model_selection_json`, `created_at`, `updated_at`, `deleted_at`, `archived_at`.
- This is T3's internal format, with no stability promise known to us. Treat any unexpected shape as "the project list cannot be read".

### Constraints and sources

Checked on `tinydell` on 2026-12-02, Desktop CLI `0.1.14-nightly.20261202.5611`.

| Fact | Source |
|---|---|
| Thread commands are `list`, `start`, `send` and `show`. None answers an approval | `t3 thread --help` |
| `t3 app` takes a project folder, not a thread | `t3 app --help` |
| `t3 project` has `add`, `remove` and `rename`, no `list` | `t3 project --help` |
| `thread start` has no permission mode flag | `t3 thread start --help` |
| T3's default for new threads is `worktree` | `~/.t3-desktop/userdata/settings.json` |
| No action is assigned to `Meta+Space` | KDE `kglobalaccel` over D-Bus |
| Handy uses `Ctrl+Space`, paste method `external_script`, typing tool `ydotool` | `~/.local/share/com.pais.handy/settings_store.json` |
| Quickshell 0.3.1 is installed and an `ii` config already exists, so the launcher needs its own config | `qs --version`, `~/.config/quickshell/` |

## Not in v1

- Model presets (`Fast`, `Default`, `Deep`).
- Picking older threads.
- Streaming reply text.
- Answering approvals or questions in the pop-up.
- Support for other users.
- Tested support for compositors other than KDE. Other `wlr-layer-shell` compositors may work, untested.

## Filled in while writing

These were **not discussed** in the design session. Change them freely.

| Gap | Proposed behaviour |
|---|---|
| A run stops at "needs you" and you answer in T3 | The launcher keeps checking the thread and notifies when it finishes or fails |
| The launcher or machine restarts during a run | Unfinished and unread thread ids are saved to disk and picked up again |
| How an `@name` is built | Lowercase title, other characters become hyphens: `Workflows Lab` becomes `@workflows-lab` |
| Which duplicate gets `-2` | The project created later |
| Archived and deleted projects | Hidden |
| What "recently used" means | Used from the launcher first, then T3's `updated_at` |
| Git project with no commits | Sending is blocked with an error |

## Build order

Steps 1 to 3 test assumptions. If one fails, revisit the design before continuing.

| # | Step | Done when |
|---|---|---|
| **1** | **Verify the permission mode** of a CLI-started thread. In the same test, record the model used when the project has no default, what `--wait --json` returns (including the thread id), when the thread id becomes available, and how `--worktree` behaves | Results are written into this spec, and the permission mode is accepted or the design changed |
| **2** | **Verify where "Open in T3" lands** with `t3 app <project folder>`, with T3 open and closed | The resulting view is written into this spec |
| **3** | **Verify Handy dictation** reaches a minimal `wlr-layer-shell` input box. Needs a person to speak | Dictated text appears in the box and is not sent automatically |
| 4 | CLI wrapper: server selection, start, send, show, exit codes, Quick project creation | A script can run a prompt and a follow-up in Quick |
| 5 | Pop-up: input, spinner, Markdown reply, Copy, follow-ups, "Open in T3" | The quick answer flow works end to end |
| 6 | Run tracking: `Ctrl+Enter`, parallel runs, "needs you", notifications | A closed run notifies on each of the three outcomes |
| 7 | Reopen behaviour, unsent text, saved state | The reopening rules above hold, also after a restart |
| 8 | `@name` routing: database read, autocomplete, worktrees | Git and non-git projects both route correctly, and unknown names are blocked |
| 9 | Failure handling and "Start T3" | Every row under Failures behaves as written |
| 10 | Start at login and bind `Meta+Space` | The pop-up works after a reboot |
