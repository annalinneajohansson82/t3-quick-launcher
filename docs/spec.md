# t3-quick-launcher: v1 spec

Status: design confirmed 2026-12-02. Not built yet. Build steps 1 and 2 done 2026-12-02; build step 3 done 2026-12-05 (see "Step 1 results", "Step 2 results", and "Step 3 results").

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
| **Model** | The project's default, otherwise the T3 default (`claude-sonnet-5-5` on 2026-12-02). During development, the CLI wrapper defaults to `opencode` / `opencode/nemotron-3.5-lightning-free` (override with `T3_LAUNCHER_PROVIDER` / `T3_LAUNCHER_MODEL`, or set both to empty to use the project/T3 default) |
| **Title** | Generated from the message |
| **Reply** | Appears all at once, as formatted and scrollable Markdown, with a Copy button |
| **Parallel runs** | Allowed |
| **Approvals and questions** | The pop-up says "needs you". You answer in T3 |
| **Open in T3** | Brings T3 to the front on the project's "New thread" screen. The pop-up shows the thread title so you can find it |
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
| Open in T3 | `t3 app <project folder>`, then on success a KWin script that focuses the T3 window |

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

## Step 1 results

Tested on `tinydell` on 2026-12-02, Desktop CLI `0.1.14-nightly.20261202.5611`, in throwaway projects, with `T3CODE_*` variables from the calling agent removed. Source for every row: that test run (CLI output, and T3's database read read-only).

**Permission decision (2026-12-02): `full-access` is accepted.** Every launcher prompt runs without approval requests. The design is unchanged.

### Permission mode

| Check | Result |
|---|---|
| Mode of a CLI-started thread | `full-access`, on all 6 test threads |
| Behaviour | A shell write inside the project and one outside it both ran with no approval request |
| Choosing another mode | `thread start` and `thread send` have no flag for it |
| Local Claude setting | `~/.claude/settings.json` has `permissions.defaultMode: auto`. The threads still ran as `full-access` |

Consequence: any prompt sent from the launcher can run commands and change files anywhere the user account can, without asking. With the Claude model tested, "needs you" was triggered by a question. No approval request occurred.

### Model

A project with no default (`default_model_selection_json` empty) ran `claude-sonnet-5-5` on `claudeAgent`. This matches `defaultModelSelection` in T3's settings. The setting was not changed to prove it is the source.

### `--wait --json`

One JSON line on stdout, printed only when the wait ends:

```json
{"threadId":"mcp:<uuid>","runId":"run:thread:mcp%3A<uuid>:ordinal:1","status":"completed","reply":"...","error":null}
```

| Case | Exit | Output |
|---|---|---|
| Completed | 0 | `status: completed`, `reply` is the text |
| Agent asks a question | 2 | `status: waiting`, `reply: null`, plus a message on stderr |
| Unknown model or `--worktree` ref | 1 | Plain text on stderr, **no JSON**, no thread created |
| Agent waits on its own background command | 0 | The wait continues, and returns the later run's reply (`ordinal:2`) |

A run that fails after it has started was not tested.

### When the thread id is available

| Invocation | Thread id |
|---|---|
| `start --json` (no `--wait`) | Returns after about 0.9 s with `threadId`, `projectId`, `runId` |
| `start --wait --json` | Only when the wait ends |
| `start --wait` (text) | `Thread <id>` on stderr after about 0.9 s, reply on stdout at the end |

### `thread show --json`

Top-level keys: `thread`, `messages`, `error`.

| Observed `thread.status` | Other fields | Meaning |
|---|---|---|
| `running` | `pendingRequestCount: 0` | Working |
| `running` | `pendingRequestCount: 1` | **Needs you** (question pending) |
| `waiting` | `pendingRequestCount: 0`, `pendingBackgroundTasks` not empty | Still working, **not** "needs you" |
| `completed` | | Finished |
| `interrupted` | | Stopped |

`status: waiting` therefore means different things in `--wait` output and in `thread show`. Use `pendingRequestCount` to detect "needs you" when polling.

### Worktrees

| Check | Result |
|---|---|
| `--worktree <commit>` | New worktree in `~/.t3-desktop/worktrees/<folder name>/t3-<id>`, on a new branch `t3/<name from the message>`, at that commit |
| Uncommitted changes | Neither the modified nor the untracked file's changes were carried over. The original folder was left as it was |
| Git project **without** `--worktree` | **Still got a new worktree.** T3's `defaultThreadEnvMode` is `worktree` |
| Non-git project without `--worktree` | Ran in the project folder |
| `--worktree` on a non-git project | Exit 1, no thread created |
| Follow-up with `thread send` | Stayed in the same worktree |

The Quick project therefore runs in its own folder only while `~/Projects/quick` is not a git repository (or if T3's setting for it is changed).

## Step 2 results

Tested on `tinydell` on 2026-12-02, Desktop app and CLI `0.1.14-nightly.20261202.5611`, in throwaway projects, with `T3CODE_*` variables from the calling agent removed. Sources: CLI output, screenshots, window state read from KWin by script, T3's database read read-only, and the app's bundled code where marked "code".

### T3 open

| Case | Result |
|---|---|
| Folder that is not yet a project | **Adds it as a project**, then shows that project's empty "New thread" screen. Exit 0 |
| Project with an existing thread | Shows the empty "New thread" screen, **not the thread**. The thread is listed under the project in the sidebar |
| Repeated calls for one project | Same unsent draft thread each time (same `threadId` on 3 requests, with another project opened in between) |
| T3 behind another window | **Stays behind.** KWin marks the window as demanding attention. The view inside T3 still changes |
| T3 minimized | **Stays minimized**, marked as demanding attention |
| T3 already focused | The view changes to the project |

- Output on success: `Opened <folder> in T3 Code.` The CLI prints no ids.
- The control socket's reply holds `projectId` and `threadId` (the draft). The request holds only a folder and a platform, so a thread cannot be asked for (code).
- An archived project is unarchived when opened (code, not tested).
- The calls came from a background process. A call from the focused pop-up was not tested. The request carries no window activation token (code), so we expect the same result.
- A KWin script setting `workspace.activeWindow` did bring T3 forward and unminimize it (with `minimized = false`). This is not part of the design.

### T3 closed

T3 Desktop was quit with `SIGTERM`. The background service (`~/.t3`) was left alone.

| Case | Result |
|---|---|
| `t3 app` with T3 closed | Exit 1 in under 1 s, `DesktopAppUnreachableError` and a stack trace on stderr |
| Does it start T3? | **No.** No T3 Desktop process 20 s later |
| Control socket | Removed when T3 quit |
| Starting T3, then retrying `t3 app` | The control socket was ready about 1 s after launch. A retry succeeded 4 s after launch |
| View after that cold start | T3 **in front and focused**, on the project's empty "New thread" screen, cursor in the input box |
| Unsent draft thread across the restart | Same `threadId` as before |

- T3 was started with `systemd-run --user`, running the same command as `~/.local/share/applications/t3code.desktop`.
- The screen was off during the test. Focus was read from KWin at the time. The view was captured about 7 minutes later, after waking the screen.
- One cold start was timed.

### Decision: the launcher focuses T3 (2026-12-02)

With T3 already running, `t3 app` does not bring the window forward, so the launcher does it with a KWin script.

- Script body that worked in the test, on the window with `resourceClass` `com.t3tools.T3Code`: `w.minimized = false; workspace.activeWindow = w;`
- Loaded with `qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.loadScript <file> <name>`, run with `org.kde.kwin.Script.run` on `/Scripting/Script<id>`, then `unloadScript <name>`.
- KDE only. On other compositors the window is expected to stay where it is.
- Not tested from the pop-up itself. Check it in build step 5.

## Step 3 results

Tested on `tinydell` on 2026-12-05, KDE Plasma on Wayland (`wayland-1`), Quickshell `0.3.1` (throwaway `shell.qml` run with `qs -p`, `~/.config/quickshell/` untouched), Handy `0.10.2`, and `ydotoold`. Sources: Quickshell log, Handy log (`~/.local/share/com.pais.handy/logs/handy.log`), `~/.local/share/com.pais.handy/settings_store.json`, and `~/.local/bin/handy-paste`.

**Result (2026-12-05): passed.** Dictated text reached the `wlr-layer-shell` input box and was not sent automatically. The design is unchanged.

| Check | Result |
|---|---|
| Surface setup | `PanelWindow` with `WlrLayer.Overlay`, `WlrKeyboardFocus.Exclusive`, `exclusiveZone: 0`, and a `TextArea` calling `forceActiveFocus()` on load |
| Focus on open | `activeFocus` became `true` automatically on launch, without clicking |
| `Ctrl+Space` global shortcut | Reached Handy while the `WlrKeyboardFocus.Exclusive` surface had focus (toggle start and stop both worked). The key events also reached the `TextArea` (`text: "\u0000"`) without inserting characters |
| Dictated text delivery | Handy ran `~/.local/bin/handy-paste`, which wrote the transcript with `wl-copy` and sent `Ctrl+V` through `ydotool` (`29:1 47:1 47:0 29:0`). `"Testing handy dictation. "` appeared in the `TextArea` (trailing space from Handy's `append_trailing_space: true`) |
| Auto-submit | **None.** `handy-paste` has `AUTO_SUBMIT=0` and Handy has `auto_submit: false`; Handy sent no `Return` key |
| Focus switching | Even with `WlrKeyboardFocus.Exclusive`, KWin allowed focus to leave the surface and return on click |

- Quickshell printed a startup warning that `quickshell-git` (`0.3.1`) was built against Qt `6.11.2` while the system has Qt `6.12.1`. It did not crash during the test, but rebuilding the AUR package is worth keeping in mind if crashes appear later.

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
