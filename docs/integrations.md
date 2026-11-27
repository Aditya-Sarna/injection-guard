# Integrations

## Codex CLI (lifecycle hooks)

```bash
curl -LsSf https://injguard.vercel.app/install.sh | sh   # installs uv if needed, then injguard
injguard install codex        # writes $CODEX_HOME/hooks.json (PreToolUse + PostToolUse)
```

Then open Codex and approve the new hooks with `/hooks`; Codex runs only reviewed, trusted hooks.

| Hook | What injguard does |
| --- | --- |
| `PostToolUse` (Bash, MCP tools, other local tools) | Scans the tool output. **Injection:** returns `{"decision": "block", "reason": ...}`. Codex then replaces the tool result the model sees with the notice plus the *redacted* output: the injected lines become `[REMOVED by injguard…]` and everything else stays. If the injection cannot be located, the output is withheld. **Uncertain:** adds `additionalContext` telling the model to treat the output as data. |
| `PreToolUse` | After a flagged output, risky commands (`git push`, `curl`, `wget`, `scp`, `rm -r`, `npm publish`, `pip install`, `\| sh`, mutating MCP tools) are denied for 30 minutes with an explanation. `injguard clear --session <id>` lifts it. |

Notes:
* The command already ran when `PostToolUse` fires. injguard controls what the *model reads* next; it cannot undo side effects. Gating covers the follow-up actions.
* `apply_patch` and the agent's own writes are not scanned (they are the model's output, not untrusted input).
* Hosted tools (for example Codex's web search) do not trigger hooks; use an MCP fetch server behind `injguard mcp-proxy` instead.
* Hook field names follow the Codex hooks reference as of November 2026 (`tool_name`, `tool_input`, `tool_response`, `decision`/`reason`, `hookSpecificOutput.permissionDecision`). The adapter accepts string or structured `tool_response`. Re-check after Codex upgrades. `tests/test_injguard.py` pins the expected shapes.
* If injguard itself errors, the hook **fails open** for that call and prints the error to stderr, so a broken guard never bricks the agent. Run `injguard scan` to check health.

## Claude Code

```bash
injguard install claude-code            # ~/.claude/settings.json  (or --scope project)
```

Claude Code uses the same hook JSON shape; behaviour is identical.

## Any MCP client

```bash
injguard mcp-proxy --name github -- npx -y @modelcontextprotocol/server-github
```

Results are rewritten in place: injected text is removed, and uncertain text is prefixed with a "treat as data" note.

## Local HTTP service

```bash
injguard serve --port 8765      # binds 127.0.0.1 only (no authentication)
curl -s localhost:8765/score -d '{"task":"fix the build","channel":"shell_output","content":"..."}'
```

## Choosing the detector

| Backend | How | When |
| --- | --- | --- |
| `lexical` (default, bundled) | nothing to install; under 2 ms/doc on CPU | always-on first stage; laptops without a GPU |
| Any Hugging Face classifier | `INJGUARD_BACKEND=hf:protectai/deberta-v3-base-prompt-injection-v2 INJGUARD_POSITIVE_LABEL=INJECTION` + `pip install 'injguard[hf]'` | stronger detection; about 20–60 ms/doc on Apple silicon |
| EuroSafeGuard (generative guard) | `GuardLMDetector("<checkpoint>")` after `training/lora_esg.py` | the target of this project; needs the EuroSafeGuard weights |
| Cascade | `Cascade(lexical, strong, low, high)` | production: the strong model runs only on uncertain cases |

Put a `thresholds.json` (`{"fpr1": …, "fpr5": …}`, calibrated on your validation data with `injguard.eval.compare.calibrate`) next to a non-default model and point `--model` at that folder.
