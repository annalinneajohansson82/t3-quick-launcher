# T3 Quick Launcher: Decision Model Research (Jev and Alternatives)

Researched on `tinydell` on 2026-12-05 against primary documentation (`docs.typesafe.ai`, OpenRouter API and docs, Ollaya/Laya GitHub repositories), local hardware checks on `tinydell`, and the launcher design in `docs/spec.md` and `docs/research-models.md`.

## Summary and Top Experiments

**What Jev is:** **Jev** (`jev-1.14.0` / `jev-latest`) is a proprietary "System One" decision model built by **TypeSafe AI**. Unlike a chat LLM, it does not generate text. You send an application `state` (such as the user's prompt) plus one or more typed questions (`choice`, `score`, `noul`, `box`), and Jev evaluates all questions in parallel in a single call, returning typed answers with calibrated probabilities and confidence scores (source: [TypeSafe System One docs](https://docs.typesafe.ai/concepts/system-one.md), [TypeSafe Models docs](https://docs.typesafe.ai/models.md)).

**How easy it is to try from `tinydell`:** Very easy. Jev is API-only, costs **$0.042 per 1M input tokens** and **$0 for output tokens** (~$0.000013 per launcher prompt, or ~1.3 cents per 1,000 prompts), and is accessible either directly at `https://api.typesafe.ai/v1/systemone` or via **OpenRouter's Decisions API** (`https://openrouter.ai/api/alpha/decisions`, model `typesafe/jev-1.14`) using an OpenRouter API key (sources: [TypeSafe Models docs](https://docs.typesafe.ai/models.md), OpenRouter Decisions API docs). No local GPU or runtime install is needed.

**Top 2 recommended first experiments for `t3-quick-launcher` (post-v1):**

1. **Experiment 1 (Best overall first try): Action vs. Quick-Answer + `full-access` Safety Gate.**
   Starts directly from Anna's seed idea. One Jev request runs two questions in parallel: a `choice` (`quick_answer` vs. `system_action` vs. `project_task`) and a `noul` (`is_destructive_or_irreversible`). Because `t3 thread start` always runs in `full-access` with no approval prompts (`docs/spec.md`, Step 1 results), this gives immediate practical safety value while letting Anna play with both `choice` and `noul` probability thresholds.
2. **Experiment 2 (Best follow-on, combines cleanly into the same call): Auto Model-Tier Routing (`Fast` / `Default` / `Deep`).**
   Directly upgrades the post-v1 "Model presets" item in `docs/spec.md`. Adds one more `choice` question to the exact same Jev call (virtually zero extra latency or cost) to pick the model tier passed to `t3 thread start --provider --model --option`, shown as an overridable pill in the pop-up.

---

## 1. What Jev Is (Primary Source Facts)

All facts below come from TypeSafe AI's official documentation (`https://docs.typesafe.ai/llms.txt`, fetched 2026-12-05) unless marked as third-party or unverified.

| Property | Detail | Source |
|---|---|---|
| **Vendor and models** | TypeSafe AI. Current models: `jev-1.14.0` (released 2026-10-14; alias `jev-latest`) and `jev-1.13.0`. Proprietary weights (API-only, no self-hosted Jev weights). | [docs.typesafe.ai/models.md](https://docs.typesafe.ai/models.md) |
| **Core primitives** | `choice` (pick one option, returns `choice`, `probabilities`, `confidence`), `score` (ordered rubric, returns `score`, `probabilities`, `confidence`), `noul` (yes/no probability from 0 to 1), `box` (image bounding box, Jev 1.14+ only). | [docs.typesafe.ai/introduction/quickstart.md](https://docs.typesafe.ai/introduction/quickstart.md), [docs.typesafe.ai/concepts/system-one.md](https://docs.typesafe.ai/concepts/system-one.md) |
| **Parallel questions** | Jev ingests `state` once and evaluates any number of questions against it in parallel in one HTTP request (bounded only by context limits). | [docs.typesafe.ai/models.md](https://docs.typesafe.ai/models.md) |
| **Endpoints** | Direct: `POST https://api.typesafe.ai/v1/systemone` (`Authorization: Bearer <TYPESAFE_API_KEY>`). OpenRouter: `POST https://openrouter.ai/api/alpha/decisions` (`Authorization: Bearer <OPENROUTER_API_KEY>`, model `typesafe/jev-1.14` or `~typesafe/jev-latest`). Note: OpenRouter's `/api/alpha/decisions` is an **alpha** endpoint and its path or schema may change. | [docs.typesafe.ai/models.md](https://docs.typesafe.ai/models.md), OpenRouter Decisions API docs |
| **Pricing** | **$0.042 per 1M input tokens** ($42 per 1B tokens). **Output tokens are $0 (free).** | [docs.typesafe.ai/models.md](https://docs.typesafe.ai/models.md) |
| **Context limits** | 64k tokens per request (`state` + all questions) and 32k tokens per individual question. Optional header `TypeSafe-Danger-Zone-Long-Context: true` raises both to 262k tokens. | [docs.typesafe.ai/models.md](https://docs.typesafe.ai/models.md) |
| **Latency** | **Unverified locally.** TypeSafe's `models.md` does not publish a fixed latency SLA. Third-party write-ups and community benchmarks report **~150 to 430 ms** (with wider reports of 70 to 500 ms). Actual round-trip time from `tinydell` should be timed before locking UX. | Community/third-party reports; **not yet measured from `tinydell`** |
| **Confidence and uncertainty** | `choice` and `score` return a `confidence` value (0 to 1) derived from how concentrated the probability distribution is. TypeSafe recommends a 3-band pattern: high probability = act automatically, medium = confirm or flag, low = fall back. | [docs.typesafe.ai/confidence.md](https://docs.typesafe.ai/confidence.md) |
| **Official SDKs** | Python (`typesafe-sdk`) and JavaScript/TypeScript (`@typesafe-ai/sdk`), plus plain HTTP (`curl` / Python `urllib`). The TypeSafe SDK can also point at OpenRouter's base URL. | [docs.typesafe.ai/sdk.md](https://docs.typesafe.ai/sdk.md), OpenRouter docs |

### Note on `typesafe/jev-router` vs. `typesafe/jev-1.14`

Querying `https://openrouter.ai/api/v1/models` on 2026-12-05 shows `typesafe/jev-router` in the standard chat model catalog (`context_length: 1000000`, dynamic pricing `"-1"`). That slug is OpenRouter's **turnkey LLM router** (it picks a chat model for you inside OpenRouter). It is **not** the custom System One decision endpoint. To ask custom routing or safety questions in `t3-quick-launcher`, use `POST /v1/systemone` (TypeSafe) or `POST /api/alpha/decisions` (OpenRouter) with `jev-1.14` / `jev-latest`.

### Known Jev Failure Modes ("Jaggedness")

TypeSafe documents specific weaknesses that matter when designing launcher rules (source: [docs.typesafe.ai/model-jaggedness.md](https://docs.typesafe.ai/model-jaggedness.md)):

- **Literal reading:** Jev answers the exact wording in `instructions` and `criteria`, not implied intent. Boundary cases must be written explicitly.
- **Weak at counting, math, and date comparisons:** Keep regexes, prefix checks (`@name`), and token counts in code, not in Jev.
- **Indirection:** Double negatives or multi-hop questions hurt accuracy. Split complex rules into simple parallel questions and combine them in Python.
- **Choice option order:** Option order can bias borderline cases; test edge cases before shipping.

---

## 2. Alternatives to Jev

If Anna wants a local/offline option, wants to avoid an alpha endpoint, or wants to compare Jev against other routers, three realistic alternatives exist:

| Option | How It Runs | Latency (Reported) | Marginal Cost | Pros | Cons | Primary Source |
|---|---|---|---|---|---|---|
| **TypeSafe Jev** (`jev-1.14`) | Cloud API (TypeSafe or OpenRouter `/api/alpha/decisions`) | ~150 to 430 ms (third-party; unverified on `tinydell`) | ~$0.000013 / prompt ($0.042/1M in, $0 out) | Purpose-built primitives (`choice`, `score`, `noul`), calibrated probabilities, parallel questions in 1 call, zero local install | Proprietary API-only; sends prompt text to cloud; OpenRouter endpoint is `alpha` | [docs.typesafe.ai/models.md](https://docs.typesafe.ai/models.md) |
| **Ollaya + Laya** (`ollaya-dev/ollaya` + `NandhaKishorM/laya`) | Local daemon (`ollaya`) serving open-weight decision models on CPU or GPU | ~516 ms for 5 questions on CPU (`laya:multilingual`); ~113 ms on RTX 5090 (`winnow:e4b`) | **$0** (local) | **Wire-identical to Jev** (`/v1/systemone`, compatible with `typesafe-sdk` 0.7.1); Apache 2.0 (`laya`); offline and private; calibrated probabilities | Needs local install (`ollaya` Rust binary + model download); CPU latency (~500 ms) is slightly slower than Jev cloud; smaller ecosystem | [github.com/ollaya-dev/ollaya](https://github.com/ollaya-dev/ollaya), [github.com/NandhaKishorM/laya](https://github.com/NandhaKishorM/laya) |
| **Fast LLM with Structured JSON** (e.g., `deepseek-v4.1-flash-1017` or `claude-haiku-5.5` via OpenRouter) | Cloud API (standard OpenRouter `/api/v1/chat/completions`) | ~400 to 1,000 ms (direct HTTP, bypassing T3 CLI; estimate) | ~$0.00003 to $0.00010 / prompt | Uses stable `/api/v1/chat/completions` endpoint; no new vendor or SDK; can also return a short reason string | No calibrated probabilities or `confidence` score; requires JSON schema parsing; slower than single-pass decision models | OpenRouter `/api/v1/models` (queried 2026-12-05), `docs/research-models.md` |
| **Local Zero-Shot Encoder** (ModernBERT / DeBERTa via ONNX Runtime) | Local in-process Python or daemon on CPU | ~20 to 100 ms on CPU (typical for small encoders; unverified on `tinydell`) | **$0** (local) | Fastest offline option; completely private | Rigid label sets; weaker on nuanced multi-part instructions than Jev; requires managing local Python/ONNX packages and weights | General ML architecture (no single repo) |

**Practical takeaway:** Start with **Jev via OpenRouter or TypeSafe API** for the first experiment (zero install, pennies per thousand runs). Because **Ollaya + Laya** implements the exact same `/v1/systemone` API, switching to a local CPU model on `tinydell` later is a one-line base-URL change.

---

## 3. Local Environment Check on `tinydell`

Checked read-only on `tinydell` on 2026-12-05 (nothing installed):

- **Hardware:** 12th Gen Intel Core i5-1235U (12 logical CPUs), 38 GiB RAM (27 GiB available), Intel Alder Lake-UP3 Iris Xe integrated graphics. **No NVIDIA/CUDA GPU.**
- **Installed runtimes:** `python3` (3.14.10), `uv` (0.13.10), `node` (v26.13.1).
- **Not installed:** `ollama`, `llama-cli`, `llama-server`, `vllm`, `lmstudio`, `ollaya`, `onnxruntime`, `torch`, `transformers`, `laya`, `typesafe_sdk`, `openrouter`.

**Implication:** Cloud API calls (Jev via `https://api.typesafe.ai/v1/systemone` or `https://openrouter.ai/api/alpha/decisions`) work immediately from Python with zero system setup. If Anna later wants local inference on `tinydell`, GPU-heavy models (like `winnow:e4b` or 7B+ Ollama models) are a poor fit; CPU-oriented decision models like `laya:multilingual` via `ollaya` are the viable local path.

---

## 4. Latency Budget in `t3-quick-launcher`

From `docs/spec.md` and `docs/research-models.md`:

- **T3 CLI thread-start floor:** ~0.9 s (`t3 thread start --json` without `--wait`).
- **Current free dev default (`opencode/deepseek-v4.1-flash-free`):** ~4.00 s warm.
- **Recommended fast models (`deepseek-v4.1-flash-1017` / `claude-haiku-5.5` via warm OpenCode):** ~1.96 s to 2.01 s end-to-end.

How a ~150 to 430 ms Jev call fits that budget:

- **If called synchronously on `Enter`:** Adds ~0.2 to 0.4 s. On a ~4.0 s run that is ~5% to 10% overhead; on a ~2.0 s run it is ~10% to 20% overhead. Acceptable, especially if Jev can save 2+ seconds by routing simple questions to a fast model or skipping unnecessary work.
- **If called debounced while typing (e.g., 350 ms after Anna pauses typing, before `Enter`):** Perceived added latency on `Enter` drops to **~0 ms** once the preview pill has settled. Even if Anna hits `Enter` immediately, the launcher can either use the in-flight request (already partly done) or fall back cleanly to defaults if Jev takes >500 ms.
- **Hard timeout rule:** Always wrap the decision call in a strict timeout (e.g., **600 ms**). If Jev times out or errors, fall back immediately to v1 default behavior so the launcher never stalls.

---

## 5. Post-v1 Use Cases for `t3-quick-launcher`

All five ideas below are designed around `docs/spec.md`: Quickshell pop-up (`Meta+Space`), `t3` CLI backend (`t3 thread start --provider --model --option`), `full-access` permission mode, `Quick` vs. `@project` routing, and `Enter` (wait) vs. `Ctrl+Enter` (fire-and-forget).

### Idea 1: Action vs. Quick-Answer Mode + `full-access` Safety Gate (Anna's Seed Idea)

`docs/spec.md` (Step 1 results) established a major real-world constraint: every CLI-started thread runs in `full-access` and can run shell commands or modify files anywhere without asking. Meanwhile, Anna uses the same plain-text input box for harmless quick questions ("what's the systemd flag to list timers?") and real system instructions ("uninstall package X" or "clean up old docker images").

- **Decision the model makes:**
  - **Input (`state`):** The raw prompt text (and whether an `@project` prefix is present).
  - **Questions (parallel in 1 call):**
    1. `intent` (`choice`): `quick_answer` (wants information, explanation, wording, or a snippet without changing the system) vs. `system_action` (asks the agent to install/remove software, change system config, manage services, or run side-effecting commands) vs. `project_work` (asks to edit code, refactor, or run repo tasks).
    2. `destructive_risk` (`noul`): "Would fulfilling this prompt delete data, uninstall software, overwrite user files, or alter system/network settings in a hard-to-reverse way?"
- **Concrete UX in the pop-up:**
  - `quick_answer` (high probability): Sends immediately to `Quick` with the fast/cheap model (and optional system hint to answer without touching the filesystem).
  - `system_action` with low `destructive_risk`: Shows a small blue badge (`Action • Default model`) and routes to a stronger, more reliable model (e.g., `claude-sonnet-5-5` or `claude-haiku-5.5`) instead of an ultra-cheap flash model.
  - `destructive_risk > 0.70` (or medium confidence on `system_action`): Pauses before calling `t3 thread start` and shows a one-line amber bar: `System action (full-access): press Enter again to run, or Esc to edit`. One extra `Enter` overrides and sends immediately.
- **Latency budget:** ~200 to 400 ms on `Enter` (or ~0 ms if debounced while typing). Strictly bounded by a 600 ms timeout that falls back to normal send.
- **Failure mode when wrong:**
  - *False positive (flags a harmless question as destructive):* Minor friction (one extra `Enter` press).
  - *False negative (misses a risky action):* Same behavior as v1 today (`full-access` runs it). It cannot make v1 less safe, only safer.
- **Fun + useful verdict:** **Top pick (#1).** Directly matches Anna's seed idea, showcases both `choice` and `noul` calibrated probabilities, and solves a real gap created by `full-access`.

### Idea 2: Automatic Model-Tier Routing (`Fast` / `Default` / `Deep`)

`docs/spec.md` lists `Model presets (Fast, Default, Deep)` under "Not in v1", and `t3 thread start` already supports `--provider`, `--model`, and `--option` (such as `effort=high` or `reasoningEffort=high`). Manually picking a preset on every prompt adds friction to a quick launcher.

- **Decision the model makes:**
  - **Input (`state`):** Prompt text + whether it targets `Quick` or an `@project`.
  - **Question:** `tier` (`choice`) with three criteria:
    - `fast`: Short factual lookup, command syntax, translation, quick rewording (routes to `deepseek-v4.1-flash-1017` or `claude-haiku-5.5`, ~2.0 s).
    - `default`: Multi-step explanation, small script, normal coding or system task (routes to project default or Sonnet).
    - `deep`: Architecture tradeoff, subtle debugging, multi-file design, or explicit "think carefully" request (routes to frontier model with high reasoning effort).
- **Concrete UX in the pop-up:**
  - Runs debounced (350 ms after typing stops) and displays a quiet pill in the bottom corner: `Auto: Fast`, `Auto: Default`, or `Auto: Deep`.
  - If `confidence < 0.55`, defaults safely to `Default` (`Auto: Default (unsure)`).
  - Pressing `Alt+1` / `Alt+2` / `Alt+3` (or clicking the pill) locks the preset manually and skips Jev for that prompt.
- **Latency budget:** ~0 ms perceived when debounced; ~200 to 400 ms if Anna hits `Enter` immediately. Easily pays for itself when it routes simple prompts to a 2.0 s Fast model instead of a 6 to 15 s Deep model.
- **Failure mode when wrong:**
  - *Under-routes (sends hard prompt to Fast):* Anna gets a shallow reply and either sends a follow-up or re-runs on Deep. Low harm, mildly annoying.
  - *Over-routes (sends simple prompt to Deep):* Costs a few extra seconds and cents.
- **Fun + useful verdict:** **Top pick (#2).** Very visible, fun to watch the pill switch live as a prompt gets more complex, and directly implements a planned post-v1 feature.

### Idea 3: Smart Submit Mode Hint (`Wait` vs. `Fire-and-Forget`)

In `docs/spec.md`, `Enter` waits with the pop-up open and `Ctrl+Enter` sends and closes (notify when done). People often hit `Enter` out of habit on a 2-minute task, then have to hit `Escape` once they realize it will take a while.

- **Decision the model makes:**
  - **Input (`state`):** Prompt text + target (`Quick` vs. `@project`).
  - **Question:** `likely_long_running` (`noul`): "Will answering this prompt likely require multiple tool calls, file edits, package installs, or web/repo research taking more than ~15 seconds?"
- **Concrete UX in the pop-up:**
  - Advisory only by default (never silently changes keybindings): when `noul > 0.75`, highlights the `Ctrl+Enter: Background` hint in the footer while Anna types.
  - Optional post-v1 toggle: "Smart Enter" where high-confidence background tasks auto-close on `Enter` with a toast (`Sent to background; press Meta+Space to view`).
- **Latency budget:** Must run debounced while typing; running it after `Enter` would delay the decision of whether to close the window.
- **Failure mode when wrong:**
  - *Advisory mode:* Essentially zero harm (just a slightly off footer highlight).
  - *Auto-close mode:* Annoying if it closes the pop-up on a 3-second question (Anna has to reopen or read the notification).
- **Fun + useful verdict:** **Nice secondary signal, weak standalone experiment.** Best added as one extra `noul` inside Idea 1 or Idea 5 rather than built on its own.

### Idea 4: Implicit `@project` Suggestion (Companion Noul Pattern)

In `docs/spec.md`, forgetting `@name` sends the prompt to `~/Projects/quick` instead of the intended project repo. Jev's official **Companion Noul** pattern ([docs.typesafe.ai/patterns/companion-noul.md](https://docs.typesafe.ai/patterns/companion-noul.md)) is built specifically for "pick one item from a list, or none of them."

- **Decision the model makes:**
  - **Input (`state`):** Plain-text prompt (only when Anna did **not** type `@`) + the top 10 to 15 recently used T3 project titles and folder names (read from `projection_projects` in `statev2.sqlite`).
  - **Questions (parallel):**
    1. `needs_project` (`noul`): "Does this prompt clearly refer to one of the listed projects rather than being a general question?"
    2. `project` (`choice`): Options = the recent `@name` slugs.
- **Concrete UX in the pop-up:**
  - Never auto-routes silently (a wrong silent worktree launch is jarring).
  - When `needs_project > 0.75` and `project.confidence > 0.70`, shows a one-keystroke chip above the input: `Did you mean @t3-quick-launcher? [Tab to apply]`.
- **Latency budget:** Debounced while typing (~200 to 400 ms). Input state stays tiny (~200 to 400 tokens for 15 project names).
- **Failure mode when wrong:**
  - *False positive:* Shows an irrelevant chip that Anna ignores by pressing `Enter`.
  - *False negative:* Prompt goes to `Quick`, same as v1.
- **Fun + useful verdict:** **Clever and genuinely useful, good #3 experiment.** Great showcase of TypeSafe's Companion Noul pattern, though less reliable if project titles are vague (e.g., `scratch-1` or `test`) without short descriptions.

### Idea 5: Combined Single-Call Pre-Flight Router (Ideas 1 + 2 + 3 Together)

Because Jev evaluates multiple questions against one `state` in **one parallel forward pass** (source: [docs.typesafe.ai/models.md](https://docs.typesafe.ai/models.md), [docs.typesafe.ai/cookbooks/parallel_questions.md](https://docs.typesafe.ai/cookbooks/parallel_questions.md)), there is almost no latency or cost penalty for asking 3 to 4 small questions together instead of 1.

- **Decision the model makes:** One `POST /v1/systemone` (or OpenRouter `/api/alpha/decisions`) call returning:
  1. `intent` (`choice`: `quick_answer` / `system_action` / `project_work`)
  2. `destructive_risk` (`noul`)
  3. `model_tier` (`choice`: `fast` / `default` / `deep`)
  4. `likely_long_running` (`noul`)
- **Concrete UX in the pop-up:**
  - One compact live status line in the footer: e.g., `Quick • Fast` or `Action • Default • Background suggested`.
  - If `destructive_risk > 0.70`, adds the amber confirm-on-second-Enter gate from Idea 1.
  - Clicking or pressing a shortcut overrides the model tier; `Enter` / `Ctrl+Enter` always respects Anna's keypress.
- **Latency budget:** Still just **one** ~150 to 430 ms call (debounced while typing, 600 ms hard timeout on submit).
- **Failure mode when wrong:** Same low-stakes failure modes as Ideas 1 to 3, and logging `{prompt, answers, user_override}` to a local JSONL file gives Anna a fun dataset to see where Jev's calibrated probabilities agree or disagree with her own choices.
- **Fun + useful verdict:** **Best architecture once Experiment 1 proves out.** Start with Idea 1 alone to keep the first build tiny, then expand the exact same JSON request into Ideas 2 and 3.

---

## 6. Comparison Matrix

| Use Case | Jev Primitives Used | Latency Impact | Wrong-Guess Impact | Best As |
|---|---|---|---|---|
| **1. Action vs. Quick-Answer + Safety Gate** | `choice` + `noul` | Low (debounced ~0 ms; submit ~200 to 400 ms) | Very low (1 extra Enter, or v1 baseline) | **First experiment (#1)** |
| **2. Auto Model-Tier Routing (`Fast`/`Default`/`Deep`)** | `choice` + `confidence` | Net negative (saves seconds by routing simple prompts to Fast) | Low (slightly slower or shallower reply; 1-key override) | **Second experiment (#2)** |
| **3. Wait vs. Fire-and-Forget Hint** | `noul` | ~0 ms (debounced advisory) | Negligible in advisory mode | Add-on question in #5 |
| **4. Implicit `@project` Suggestion** | `noul` + `choice` (Companion Noul) | ~0 ms (debounced chip) | Negligible (ignore chip) | Third experiment (#3) |
| **5. Combined Pre-Flight Router (1+2+3)** | 2 `choice` + 2 `noul` in 1 call | Same 1 call as Idea 1 | Low, easy to log and tune thresholds | Post-v1 target architecture |

---

## 7. Concrete First-Experiment Sketch (Zero-Risk Prototype)

Before touching Quickshell UI, Anna can test Jev's speed and accuracy from `tinydell` in ~15 minutes with a small standalone Python script:

1. **Endpoint:** Call `POST https://openrouter.ai/api/alpha/decisions` with `model: "typesafe/jev-1.14"` (using her existing OpenRouter key) or `POST https://api.typesafe.ai/v1/systemone` with `model: "jev-latest"`.
2. **Test set:** Run 15 to 20 real prompts she would actually type into `Meta+Space` (e.g., `"how do I check disk usage by folder"`, `"uninstall libreoffice"`, `"rm -rf my old docker volumes"`, `"explain why wayland layer-shell steals focus"`, `"refactor the CLI wrapper in @t3-quick-launcher to add retries"`).
3. **Measure two things:**
   - Wall-clock p50 and p95 latency from `tinydell` (verifying whether it stays under the 500 ms budget).
   - Whether `intent`, `destructive_risk`, and `model_tier` probabilities separate cleanly enough to pick simple thresholds (e.g., `0.70`).
4. **If it feels great:** Wire the single HTTP call behind a feature flag in `t3-launcher-cli` (or the Quickshell daemon) with a 600 ms timeout and a local JSONL log of decisions vs. overrides.
