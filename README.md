# t3-quick-launcher

A lightweight, Wayland-portable quick-start pop-up launcher for T3 Code, inspired by Ulauncher and Albert.

## Initial direction (pre-spec)

- **UI:** Small Quickshell (`wlr-layer-shell`) pop-up triggered by a desktop shortcut. Works on KDE Plasma Wayland and any other `wlr-layer-shell` Wayland compositor (Hyprland, niri, Sway, COSMIC).
- **Backend:** Calls the local `t3` CLI (`t3 thread start`, `t3 thread send`, `t3 app`) against the running T3 Desktop server.
- **Routing:** Plain text starts a fresh thread in one default project (auto-titled, using the project's default model). `@project <prompt>` routes to a matching project alias.
- **After Enter:** Stays open with a spinner, displays the reply in the pop-up, allows follow-up messages, and offers an "Open in T3" action. Pressing Escape dismisses the pop-up while letting the run finish in the background with a desktop notification (`notify-send`).
- **Voice:** Designed so Handy dictation can type directly into the focused input box for review before sending.
- **Deferred to v2:** Model preset pills (`Fast` / `Default` / `Deep`) and picking older threads from the bar.
