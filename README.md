# t3-quick-launcher

A lightweight quick-start pop-up launcher for T3 Code, inspired by Ulauncher and Albert.

**Status:** v1 designed, not built yet. Full details: [docs/spec.md](docs/spec.md).

## v1 in short

- **UI:** Small Quickshell (`wlr-layer-shell`) pop-up on `Meta+Space`. Built and tested for KDE Plasma Wayland. Other `wlr-layer-shell` compositors are untested.
- **Backend:** The local `t3` CLI against the T3 Desktop server. The project list is read from T3's database, read-only.
- **Sending:** `Enter` waits and shows the reply, with follow-ups. `Ctrl+Enter` sends and closes. `Escape` closes while the run continues.
- **Routing:** Plain text starts a thread in the Quick project (`~/Projects/quick`). `@project <prompt>` goes to that project, in a new worktree if it uses git.
- **Attention:** Desktop notifications for finished, failed and "needs you". Approvals and questions are answered in T3.
- **Voice:** Handy dictation types into the input box for review before sending.

## Not in v1

Model presets, picking older threads, streaming replies, answering approvals in the pop-up, and support for other users.
