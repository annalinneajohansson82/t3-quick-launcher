# T3 Quick Launcher: Model Research (Speed and Cost)

Researched on `tinydell` on 2026-12-05 against Anna's enabled T3 Desktop providers, live OpenRouter pricing, official provider documentation, and local end-to-end timing tests via `./bin/t3-launcher-cli quick`.

## Summary and Recommendations

| Category | Top Pick (Provider / Model) | Measured End-to-End Time | Marginal Cost | Why It Wins |
|---|---|---|---|---|
| **Quickest** | `opencode` / `openrouter/deepseek/deepseek-v4.1-flash-1017` | **1.96 s** (warm) | $0.02 / 1M in, $0.20 / 1M out (~$0.00006/turn) | Fastest measured run overall; near T3's ~0.9 s thread-start floor once OpenCode is warm |
| **Quickest (runner-up, higher general quality)** | `opencode` / `openrouter/anthropic/claude-haiku-5.5` | **2.01 s** (warm) | $0.10 / 1M in, $0.50 / 1M out (~$0.00023/turn) | Virtually tied for fastest (0.05 s behind) with strong instruction-following and formatting |
| **Cheapest ($0 free, fast)** | `opencode` / `opencode/nemotron-3.5-lightning-free` | **2.51 s** (warm) | **$0.00** (OpenCode Console free tier) | Free and 1.5 s faster than the current dev default (`deepseek-v4.1-flash-free` at 4.00 s warm) |
| **Cheapest (subscription-included)** | `claudeAgent` / `claude-haiku-5-5` | **3.00 s** | **$0.00 marginal** (uses Claude plan quota; uncertain if API-billed) | No OpenRouter spend; ~1.0 s slower than OpenCode due to Claude session startup |
| **Best combined (paid)** | `opencode` / `openrouter/deepseek/deepseek-v4.1-flash-1017` (or `openrouter/anthropic/claude-haiku-5.5` for better prose/code) | **1.96 s** to **2.01 s** (warm) | **~$0.00006** to **~$0.00023/turn** (~$0.06 to $0.23 per 1,000 quick prompts) | Sub-2.1 s replies at a fraction of a tenth of a cent per prompt, with no free-tier promo expiry risk |
| **Best combined ($0 free)** | `opencode` / `opencode/nemotron-3.5-lightning-free` | **2.51 s** (warm) | **$0.00** | Beats `opencode/deepseek-v4.1-flash-free` (4.00 s warm / 4.82 s earlier) by ~1.5 s while staying free |

**Hidden baseline cost to note:** By default, `t3-launcher-cli quick` passes `--generate-title`, which calls T3's `textGenerationModelSelection` (`openrouter` / `~anthropic/claude-haiku-latest` in `~/.t3-desktop/userdata/settings.json`). Even when the main reply model is `$0`, title generation still makes a tiny OpenRouter Haiku call unless `--no-generate-title` is set.

## Enabled Providers in Anna's T3 Desktop

Sources: T3 `orchestrator_capabilities` tool output and `~/.t3-desktop/userdata/settings.json` (read-only, 2026-12-05). Disabled providers (`fx`, `kiro`, `muse`, `pi`) were excluded.

| Provider (`providerInstanceId`) | Display Name | Models Available | Fast / Cheap Tier Available? | Billing Model |
|---|---|---|---|---|
| `opencode` | OpenCode | 347 (12 `opencode/*` + 335 `openrouter/*`) | Yes: free Zen/Console models and ultra-cheap OpenRouter models | $0 free tier + OpenRouter pay-per-token (`settings.json`) |
| `claudeAgent` | Claude | 56 (native Claude + catalog models) | Yes: `claude-haiku-5-5`, `claude-haiku-4-5` | Claude subscription quota or Anthropic API (exact account billing not verified locally) |
| `acpRegistry_github_copilot` | GitHub Copilot | 30 | Yes: `mai-code-2-flash`, `mai-code-1.1-flash`, `claude-haiku-5.5`, `gemini-3.8-flash` | GitHub Copilot plan (0.25x to 0.33x legacy multiplier or AI Credits) |
| `antigravity` | Antigravity | 8 (`gemini-4-*`, orchestrators, Claude 5.5 Opus/Sonnet) | No flash/lite/haiku tier; `gemini-4-neon` is T3's current default | Antigravity subscription/quota |
| `codex` | Codex | 8 (`gpt-6.*`, `gpt-5.6-luna`) | No mini/nano tier; all models are reasoning models (default `reasoningEffort: low` on 6.1/6.2) | Codex / ChatGPT subscription or OpenAI API |
| `cursor` | Grok Build | 14 (`default`, `grok-4.7`, `grok-4.6`, `composer-2.5`, `gemini-4-neon`, `gpt-6.*`) | No ultra-cheap tier; models default to high reasoning (`grok-4.7` has `fastMode: true` + `reasoning_effort: high`) | Cursor / Grok Build subscription |

## Local End-to-End Timing Spot-Check

**Method:** Ran `./bin/t3-launcher-cli quick --provider <p> --model <m> "Reply with just: ok"` sequentially on `tinydell` on 2026-12-05 and timed wall-clock completion with Python's `time.perf_counter()`. All runs returned `outcome=completed`, `exit=0`, `reply='ok'`.

**Uncertainty note:** These are single-run spot-checks (two runs for `gpt-4.1-nano` to isolate cold vs warm startup). Network jitter and provider load can shift any single run by +/-0.5 s or more.

| Provider | Model | Run Type | End-to-End Time | Source |
|---|---|---|---|---|
| `opencode` | `openrouter/deepseek/deepseek-v4.1-flash-1017` | Warm | **1.96 s** | Local test, 2026-12-05 |
| `opencode` | `openrouter/anthropic/claude-haiku-5.5` | Warm | **2.01 s** | Local test, 2026-12-05 |
| `opencode` | `openrouter/openai/gpt-4.1-nano` | Warm | **2.13 s** | Local test, 2026-12-05 |
| `opencode` | `opencode/nemotron-3.5-lightning-free` | Warm | **2.51 s** | Local test, 2026-12-05 |
| `claudeAgent` | `claude-haiku-5-5` | Cold/first | **3.00 s** | Local test, 2026-12-05 |
| `opencode` | `opencode/deepseek-v4.1-flash-free` | Warm | **4.00 s** | Local test, 2026-12-05 |
| `opencode` | `openrouter/openai/gpt-4.1-nano` | Cold (1st OpenCode call) | **4.12 s** | Local test, 2026-12-05 |
| `opencode` | `openrouter/deepseek/deepseek-v4.1-flash` | Prior measurement | **4.35 s** | Prior session benchmark |
| `opencode` | `opencode/deepseek-v4.1-flash-free` | Prior measurement | **4.82 s** | Prior session benchmark |
| `acpRegistry_github_copilot` | `mai-code-2-flash` | Cold/first | **5.67 s** | Local test, 2026-12-05 |

### Latency Breakdown (Startup Overhead vs Inference)

- **T3 CLI + thread creation floor:** About **0.9 s** before the model finishes. Step 1 tests in `docs/spec.md` measured `t3 thread start --json` (no `--wait`) returning after ~0.9 s.
- **OpenCode cold vs warm startup:** `openrouter/openai/gpt-4.1-nano` took **4.12 s** on the first OpenCode run and **2.13 s** immediately after. That indicates roughly **2.0 s** of cold OpenCode startup overhead, and only **~1.0 to 1.2 s** of warm OpenCode + model inference overhead above T3's ~0.9 s floor.
- **Claude (`claudeAgent`) overhead:** `claudeAgent` + `claude-haiku-5-5` took **3.00 s**, which is **0.99 s slower** than the same model via `opencode` + `openrouter/anthropic/claude-haiku-5.5` (**2.01 s**). `~/.claude/settings.json` also runs a `SessionStart` hook (`herdr-agent-state.sh`) and a `Stop` hook (`sync-and-push.sh`), which add per-session overhead.
- **GitHub Copilot (`acpRegistry_github_copilot`) overhead:** `mai-code-2-flash` took **5.67 s**, reflecting ACP agent startup plus model inference. Even with a fast Flash model, Copilot ACP is ~2.5 to 3.5 s slower than warm OpenCode for single-turn quick prompts.
- **Model speed differences on warm OpenCode:** `openrouter/deepseek/deepseek-v4.1-flash-1017` (1.96 s), `openrouter/anthropic/claude-haiku-5.5` (2.01 s), and `openrouter/openai/gpt-4.1-nano` (2.13 s) are clustered at the ~2.0 s floor. `opencode/nemotron-3.5-lightning-free` is close behind at 2.51 s. `opencode/deepseek-v4.1-flash-free` took 4.00 s even warm, likely due to default reasoning/thinking or slower free-tier routing.

## Exact Pricing Comparison

**Token-cost estimate assumptions (marked as estimate):** A typical `t3-quick-launcher` quick-answer turn is estimated at **1,500 input tokens** (harness system prompt + `~/Projects/quick` instructions + short user prompt) and **150 output tokens** (brief answer, per `QUICK_INSTRUCTIONS` in `src/t3_launcher/cli.py`). Actual token counts vary with harness system prompt size and follow-up turns.

### OpenRouter Pay-Per-Token Models (via `opencode`)

Source: OpenRouter public API `https://openrouter.ai/api/v1/models`, queried 2026-12-05. All models below are confirmed present in Anna's `opencode` catalog via `orchestrator_capabilities`.

| OpenCode Model ID | Input ($/1M) | Output ($/1M) | Cache Read ($/1M) | Est. Cost / Turn (1.5k in / 150 out) | Est. Cost / 1,000 Turns |
|---|---|---|---|---|---|
| `openrouter/deepseek/deepseek-v4.1-flash-1017` | $0.0200 | $0.2000 | $0.0010 | **$0.000060** | **$0.06** |
| `openrouter/deepseek/deepseek-v4.1-flash` | $0.0503 | $0.4800 | $0.0180 | **$0.000147** | **$0.15** |
| `openrouter/openai/gpt-4.1-nano` | $0.1000 | $0.4000 | $0.0300 | **$0.000210** | **$0.21** |
| `openrouter/anthropic/claude-haiku-5.5` | $0.1000 | $0.5000 | $0.0100 | **$0.000225** | **$0.23** |
| `openrouter/qwen/qwen3.8-flash` | $0.1500 | $0.4700 | $0.0160 | **$0.000296** | **$0.30** |
| `openrouter/z-ai/glm-5.3-flash` | $0.1500 | $0.5000 | $0.0300 | **$0.000300** | **$0.30** |
| `openrouter/openai/gpt-5.4-nano` | $0.2000 | $1.2500 | $0.0200 | **$0.000487** | **$0.49** |
| `openrouter/google/gemini-3.1-flash-lite` | $0.2500 | $1.5000 | $0.0250 | **$0.000600** | **$0.60** |
| `openrouter/google/gemini-3.5-flash-lite` | $0.3000 | $2.5000 | $0.0300 | **$0.000825** | **$0.83** |
| `openrouter/google/gemini-3.8-flash` | $0.8250 | $4.1250 | $0.0825 | **$0.001856** | **$1.86** |

*Note on Anthropic first-party pricing:* Anthropic's published Claude Haiku 5.5 standard rate (prompts up to 100K tokens) matches OpenRouter at **$0.10/1M input**, **$0.50/1M output**, and **$0.01/1M cache read** (sources: Anthropic pricing docs and OpenRouter API, 2026-12-05).

### Free and Subscription-Included Options

| Provider / Model | Cost | Caveats and Limits | Source |
|---|---|---|---|
| `opencode` / `opencode/nemotron-3.5-lightning-free` | **$0.00** | Free-tier model on OpenCode Console (`opencode.ai/inference/openai/v1/chat/completions`); promotional/free availability can change over time | `https://opencode.ai/docs/zen/`, `orchestrator_capabilities` |
| `opencode` / `opencode/deepseek-v4.1-flash-free` | **$0.00** | Free tier on OpenCode Console (smaller ~200K context vs 1M paid; limited-time free promo); measured slower at 4.00 s warm | `https://opencode.ai/docs/zen/`, local test |
| `opencode` / `openrouter/*:free` (e.g. `openrouter/google/gemma-4-26b-a4b-it:free`, `openrouter/openrouter/free`) | **$0.00** | $0.00/M in OpenRouter API, but subject to strict free-tier rate limits and occasional queue latency (not timed) | OpenRouter `/api/v1/models` API |
| `claudeAgent` / `claude-haiku-5-5` | **$0.00 marginal** (on Claude subscription) | Consumes Claude plan usage quota; 3.00 s end-to-end (~1 s slower than OpenCode); exact local billing mode (Pro/Max vs API) was not inspected | `~/.claude/settings.json`, local test |
| `acpRegistry_github_copilot` / `mai-code-2-flash` or `claude-haiku-5.5` | **0.33x multiplier** (legacy plans) or **GitHub AI Credits** | Included in Copilot subscription allowance, but slowest startup in testing (5.67 s for `mai-code-2-flash`) | GitHub Docs (`docs.github.com`), local test |

## Practical Recommendation for `t3-quick-launcher`

1. **For everyday production use in Quick (best combined):** Use `opencode` with **`openrouter/deepseek/deepseek-v4.1-flash-1017`** (1.96 s warm, ~$0.06 per 1,000 prompts) or **`openrouter/anthropic/claude-haiku-5.5`** (2.01 s warm, ~$0.23 per 1,000 prompts). Pick Haiku 5.5 if you want stronger writing/code answers for an extra ~$0.17 per 1,000 prompts; pick DeepSeek V4.1 Flash 1017 if you want the absolute lowest paid cost and fastest measured latency.
2. **For zero-cost dev/testing (replacing the current dev default):** Switch the dev default in `src/t3_launcher/cli.py` from `opencode/deepseek-v4.1-flash-free` (4.00 s warm) to **`opencode/nemotron-3.5-lightning-free`** (2.51 s warm). It stays $0 and cuts ~1.5 s off every test run.
3. **If you want zero OpenRouter spend without relying on OpenCode free promos:** Use `claudeAgent` with **`claude-haiku-5-5`** (3.00 s). It is 1 s slower than OpenCode but avoids OpenRouter billing for the main reply.
4. **Avoid for quick-launcher defaults:** `acpRegistry_github_copilot` (5.67 s startup overhead even on a Flash model), `antigravity` / `codex` / `cursor` (no ultra-cheap flash/nano tier; heavier reasoning defaults). Keep those for project-specific `@name` coding tasks instead.
