---
name: codex-reset-credits
description: Query ChatGPT/Codex reset-credit availability from the local Codex auth file and render the result as a polished SVG image. Use when the user asks to check Codex reset counts, Codex reset credits, remaining reset quota, reset expiration times, or wants a visual/SVG summary of Codex reset usage.
---

# Codex Reset Credits

## Quick Start

Run the bundled script whenever the user asks for Codex reset-credit status. The script returns a dashboard-style SVG with a large available-count metric, next-expiry summary, and a visual timeline for each credit:

```bash
python3 /Users/azure/.codex/skills/codex-reset-credits/scripts/codex_reset_credits_svg.py --output /tmp/codex-reset-credits.svg
```

Then return the SVG to the user with Markdown image syntax:

```markdown
![Codex reset credits](/tmp/codex-reset-credits.svg)
```

## Options

- Use `--timezone Asia/Shanghai` by default so all visible times, remaining time, and progress calculations use Beijing time.
- Use another IANA timezone only when the user explicitly asks for a different local time.
- Use `--auth-path /path/to/auth.json` only when the user provides a nonstandard Codex auth file.
- Use `--sample` only for smoke tests or demos; real user requests should call the live endpoint.

## Behavior

The script reads `~/.codex/auth.json`, uses `tokens.access_token` and optional `tokens.account_id`, calls `https://chatgpt.com/backend-api/wham/rate-limit-reset-credits`, and writes a self-contained SVG. Prefer showing the SVG directly instead of translating it into a text table.

If the auth file is missing, tokens are invalid, the network request fails, or the API returns an error, the script still writes an SVG containing a clear error message. Show that SVG to the user and summarize the error briefly.
