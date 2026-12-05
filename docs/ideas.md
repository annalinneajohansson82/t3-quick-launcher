# t3-quick-launcher: Post-v1 Ideas Log

Parked ideas to revisit after v1 ships. Keep entries short, concrete, and linked to supporting research.

## 1. Decision-model routing and `full-access` safety gate (Jev / Ollaya + Laya)

- **Status:** Parked for post-v1.
- **Why it fits:** Deterministic classification with clear criteria, not open-ended reasoning. False positives (flagging a harmless prompt as destructive) are cheap (one extra `Enter`), which is much safer than false negatives under `full-access`.
- **Two questions in one call:**
  1. **Action vs. quick answer + safety gate:** Classify `intent` (`quick_answer` / `system_action` / `project_work`) and `destructive_risk` (yes/no probability). Harmless quick answers send immediately; risky system actions pause with an inline amber bar (`System action (full-access): press Enter again to run, or Esc to edit`).
  2. **Auto model-tier routing (`Fast` / `Default` / `Deep`):** Covers the post-v1 "Model presets" item in [spec.md](spec.md). Runs debounced while typing (~0 ms perceived delay on `Enter`), shows an overridable `Auto: Fast / Default / Deep` pill, and passes `--provider`, `--model`, and `--option` to `t3 thread start`.
- **Model options:**
  - **First try (cloud, zero install):** TypeSafe **Jev** (`jev-1.14`) via OpenRouter's alpha Decisions API or TypeSafe API ($0.042/1M input tokens, $0 output).
  - **Local fallback later (`tinydell` CPU):** **Ollaya + Laya** (`laya:multilingual`, Apache 2.0, wire-identical to Jev's `/v1/systemone`). Viable on `tinydell`'s i5-1235U (12 logical CPUs, 38 GiB RAM, no CUDA GPU) at ~516 ms reported for 5 parallel questions on CPU (not yet benchmarked locally; GPU-heavy models like `winnow:e4b` are not a good fit). Requires installing the `ollaya` Rust binary and downloading Laya weights; switching from Jev's cloud API later is a one-line base-URL change.
- **Research:** [research-decision-models.md](research-decision-models.md) (Jev, Ollaya + Laya, full brainstorm) and [research-models.md](research-models.md) (fast/cheap target models for `Fast` / `Default` / `Deep`).
