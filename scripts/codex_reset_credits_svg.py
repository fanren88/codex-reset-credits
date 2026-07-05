#!/usr/bin/env python3
import argparse
import html
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


API_URL = "https://chatgpt.com/backend-api/wham/rate-limit-reset-credits"
DEFAULT_AUTH_PATH = Path.home() / ".codex" / "auth.json"
DEFAULT_TIMEZONE = "Asia/Shanghai"


def parse_time(timestamp: str | None) -> datetime | None:
    if not timestamp:
        return None
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))


def format_remaining(expires_at: str | None, tz: ZoneInfo, reference_time: datetime) -> str:
    parsed = parse_time(expires_at)
    if not parsed:
        return "-"

    expires = parsed.astimezone(tz)
    delta = expires - reference_time

    if delta.total_seconds() <= 0:
        return "已过期"

    days = delta.days
    hours = delta.seconds // 3600
    minutes = delta.seconds % 3600 // 60

    if days > 0:
        return f"{days}天 {hours}小时"
    if hours > 0:
        return f"{hours}小时 {minutes}分钟"
    return f"{minutes}分钟"


def load_tokens(auth_path: Path) -> dict:
    if not auth_path.exists():
        raise FileNotFoundError(f"Auth file not found: {auth_path}")

    auth_data = json.loads(auth_path.read_text(encoding="utf-8"))
    tokens = auth_data.get("tokens")
    if not tokens:
        raise KeyError("Missing tokens field in auth.json")
    return tokens


def build_headers(tokens: dict) -> dict:
    access_token = tokens.get("access_token")
    if not access_token:
        raise KeyError("Missing tokens.access_token in auth.json")

    headers = {
        "Authorization": f"Bearer {access_token}",
        "OpenAI-Beta": "codex-1",
        "originator": "Codex Desktop",
    }

    account_id = tokens.get("account_id")
    if account_id:
        headers["ChatGPT-Account-ID"] = account_id

    return headers


def fetch_payload(headers: dict) -> dict:
    request = urllib.request.Request(API_URL, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        response_body = response.read().decode("utf-8")
    return json.loads(response_body)


def sample_payload() -> dict:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return {
        "available_count": 3,
        "credits": [
            {
                "granted_at": (now - timedelta(hours=2)).isoformat().replace("+00:00", "Z"),
                "expires_at": (now + timedelta(days=5, hours=7)).isoformat().replace("+00:00", "Z"),
            },
            {
                "granted_at": (now - timedelta(days=1, hours=4)).isoformat().replace("+00:00", "Z"),
                "expires_at": (now + timedelta(days=2, hours=3)).isoformat().replace("+00:00", "Z"),
            },
            {
                "granted_at": (now - timedelta(days=3)).isoformat().replace("+00:00", "Z"),
                "expires_at": (now + timedelta(hours=9, minutes=30)).isoformat().replace("+00:00", "Z"),
            },
        ],
    }


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def status_color(remaining: str) -> tuple[str, str]:
    if remaining == "已过期":
        return "#ef4444", "#fff1ed"
    if remaining.endswith("分钟") or remaining.startswith("0小时"):
        return "#f97316", "#fff3e8"
    return "#ff6b55", "#fff4ea"


def credit_progress(credit: dict, tz: ZoneInfo, reference_time: datetime) -> int:
    granted = parse_time(credit.get("granted_at"))
    expires = parse_time(credit.get("expires_at"))
    if not granted or not expires:
        return 0

    start = granted.astimezone(tz)
    end = expires.astimezone(tz)
    total = (end - start).total_seconds()
    if total <= 0:
        return 100

    used = (reference_time - start).total_seconds()
    return max(0, min(100, round((used / total) * 100)))


def compact_time(timestamp: str | None, tz: ZoneInfo) -> str:
    parsed = parse_time(timestamp)
    if not parsed:
        return "-"
    local_time = parsed.astimezone(tz)
    return f"{local_time.month}月{local_time.day}日 {local_time:%H:%M}"


def format_generated_time(value: datetime, tz: ZoneInfo) -> str:
    local_time = value.astimezone(tz)
    return f"{local_time.year}年{local_time.month}月{local_time.day}日 {local_time:%H:%M:%S}"


def safe_int(value: object) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def sort_credits_by_expiry(credits: list[dict]) -> list[dict]:
    return sorted(
        credits,
        key=lambda item: parse_time(item.get("expires_at")) or datetime.max.replace(tzinfo=timezone.utc),
    )


def earliest_expiry(credits: list[dict], tz: ZoneInfo) -> str:
    if not credits:
        return "-"
    sorted_credits = sort_credits_by_expiry(credits)
    return compact_time(sorted_credits[0].get("expires_at"), tz)


def render_svg(payload: dict, tz: ZoneInfo, generated_at: datetime) -> str:
    credits = payload.get("credits") or []
    available_count = safe_int(payload.get("available_count", 0))
    reference_time = generated_at.astimezone(tz)
    rows = []

    width = 1600
    content_x = 84
    card_w = 1432
    list_x = content_x
    list_top = 446
    row_h = 90
    list_w = card_w
    list_header_h = 96
    list_body_h = len(credits) * row_h if credits else 98
    list_h = list_header_h + list_body_h
    height = list_top + list_h + 98

    for credit in sort_credits_by_expiry(credits):
        granted_at = compact_time(credit.get("granted_at"), tz)
        expires_at = compact_time(credit.get("expires_at"), tz)
        remaining = format_remaining(credit.get("expires_at"), tz, reference_time)
        color, bg = status_color(remaining)
        progress = credit_progress(credit, tz, reference_time)
        progress_w = round(272 * progress / 100)
        y = list_top + list_header_h + len(rows) * row_h
        rows.append(
            f"""
  <g>
    <line x1="{list_x + 38}" y1="{y}" x2="{list_x + list_w - 38}" y2="{y}" stroke="#ead8c8"/>
    <circle cx="145" cy="{y + 47}" r="8" fill="{color}"/>
    <text x="188" y="{y + 55}" class="row-meta">{esc(granted_at)} → {esc(expires_at)}</text>
    <rect x="682" y="{y + 22}" width="244" height="52" rx="26" fill="{bg}"/>
    <text x="804" y="{y + 56}" text-anchor="middle" class="pill" fill="{color}">{esc(remaining)}</text>
    <rect x="1098" y="{y + 39}" width="272" height="14" rx="7" fill="#f2e8de"/>
    <rect x="1098" y="{y + 39}" width="{progress_w}" height="14" rx="7" fill="{color}"/>
    <text x="1420" y="{y + 55}" class="row-percent">{progress}%</text>
  </g>"""
        )

    if not rows:
        rows.append(
            f"""
  <g>
    <line x1="{list_x + 24}" y1="{list_top + list_header_h}" x2="{list_x + list_w - 24}" y2="{list_top + list_header_h}" stroke="#3a2b2f"/>
    <text x="480" y="{list_top + 98}" text-anchor="middle" class="empty">暂无重置额度记录</text>
    <text x="480" y="{list_top + 128}" text-anchor="middle" class="empty-sub">接口返回的额度列表为空。</text>
  </g>"""
        )

    count_color = "#ff6b55" if available_count > 0 else "#ef4444"
    nearest_expiry = earliest_expiry(credits, tz)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Codex 重置额度">
  <defs>
    <style>
      .eyebrow {{ font: 850 24px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #ff6b55; letter-spacing: 7px; }}
      .title {{ font: 850 58px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #3b251d; letter-spacing: 0; }}
      .panel-label {{ font: 800 25px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #806659; }}
      .panel-value {{ font: 850 52px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #3b251d; letter-spacing: 0; }}
      .panel-count {{ fill: {count_color}; }}
      .section {{ font: 850 28px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #4b332a; }}
      .section-sub {{ font: 700 22px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #8b7064; }}
      .table-head {{ font: 800 22px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #8b7064; letter-spacing: 0; }}
      .row-meta {{ font: 750 24px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: #65483e; }}
      .row-percent {{ font: 850 22px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #65483e; }}
      .pill {{ font: 850 24px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
      .empty {{ font: 800 24px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #4b332a; }}
      .empty-sub {{ font: 600 18px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #8b7064; }}
    </style>
    <filter id="cardShadow" x="-8%" y="-10%" width="116%" height="130%">
      <feDropShadow dx="0" dy="12" stdDeviation="16" flood-color="#9f6b3f" flood-opacity=".16"/>
    </filter>
    <linearGradient id="pageBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#fffaf3"/>
      <stop offset="48%" stop-color="#fffdf9"/>
      <stop offset="100%" stop-color="#fff1df"/>
    </linearGradient>
    <linearGradient id="iconBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ffe6c7"/>
      <stop offset="100%" stop-color="#fff4e7"/>
    </linearGradient>
  </defs>
  <rect width="{width}" height="{height}" rx="24" fill="url(#pageBg)"/>
  <path d="M1260 0c88 96 190 84 250 172 38 56 42 106 90 134V0z" fill="#ffe8c7" opacity=".55"/>
  <path d="M0 {height - 94}c146 42 388 12 446 94H0z" fill="#fff0dc" opacity=".72"/>
  <text x="84" y="90" class="eyebrow">CODEX RESET</text>
  <text x="84" y="164" class="title">重置额度</text>

  <g filter="url(#cardShadow)">
    <rect x="{content_x}" y="204" width="{card_w}" height="204" rx="18" fill="#fffefa" fill-opacity=".86" stroke="#ead2bd"/>
  </g>
  <rect x="122" y="242" width="112" height="112" rx="30" fill="url(#iconBg)"/>
  <path d="M188 277a34 34 0 1 1-29 17" fill="none" stroke="#ff6b55" stroke-width="8" stroke-linecap="round"/>
  <path d="M161 279l-18 4 7-17" fill="#ff6b55"/>
  <text x="266" y="276" class="panel-label">当前可用</text>
  <text x="266" y="349" class="panel-value"><tspan class="panel-count">{available_count}</tspan> 次重置</text>
  <line x1="780" y1="242" x2="780" y2="368" stroke="#ead2bd" stroke-width="2"/>
  <rect x="826" y="244" width="112" height="112" rx="30" fill="url(#iconBg)"/>
  <rect x="858" y="279" width="42" height="48" rx="8" fill="none" stroke="#ff6b55" stroke-width="5"/>
  <line x1="858" y1="292" x2="900" y2="292" stroke="#ff6b55" stroke-width="5"/>
  <circle cx="869" cy="305" r="3" fill="#ff6b55"/>
  <circle cx="889" cy="305" r="3" fill="#ff6b55"/>
  <circle cx="869" cy="321" r="3" fill="#ff6b55"/>
  <circle cx="889" cy="321" r="3" fill="#ff6b55"/>
  <circle cx="902" cy="318" r="13" fill="#fff5ea" stroke="#ff6b55" stroke-width="3"/>
  <path d="M902 310v9l7 4" fill="none" stroke="#ff6b55" stroke-width="3" stroke-linecap="round"/>
  <text x="972" y="276" class="panel-label">最近过期</text>
  <text x="972" y="349" class="panel-value">{esc(nearest_expiry)}</text>

  <g filter="url(#cardShadow)">
    <rect x="{list_x}" y="{list_top}" width="{list_w}" height="{list_h}" rx="18" fill="#fffefa" fill-opacity=".9" stroke="#ead2bd"/>
  </g>
  <text x="134" y="{list_top + 58}" class="section">有效期</text>
  <text x="274" y="{list_top + 58}" class="section-sub">按到期时间排序</text>
  <text x="718" y="{list_top + 58}" class="table-head">剩余时间</text>
  <text x="1100" y="{list_top + 58}" class="table-head">周期进度</text>
{''.join(rows)}
</svg>
"""


def render_error_svg(message: str, tz: ZoneInfo | None = None) -> str:
    now = datetime.now(tz or timezone.utc)
    generated_text = format_generated_time(now, tz) if tz else now.strftime("%Y年%m月%d日 %H:%M:%S UTC")
    safe_message = esc(message)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="360" viewBox="0 0 920 360" role="img" aria-label="Codex 重置额度错误">
  <rect width="920" height="360" rx="28" fill="#450a0a"/>
  <rect x="28" y="28" width="864" height="304" rx="22" fill="#fff7ed"/>
  <circle cx="84" cy="88" r="24" fill="#ef4444"/>
  <text x="84" y="98" text-anchor="middle" font-size="28" font-weight="900" fill="#fff">!</text>
  <text x="128" y="82" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="32" font-weight="800" fill="#7f1d1d">Codex 重置额度</text>
  <text x="130" y="114" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="16" font-weight="600" fill="#9a3412">无法获取重置额度数据 · {esc(generated_text)}</text>
  <foreignObject x="64" y="154" width="792" height="120">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font: 600 18px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; color: #431407; line-height: 1.45; overflow-wrap: anywhere;">
      {safe_message}
    </div>
  </foreignObject>
</svg>
"""


def write_svg(path: Path, svg: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Codex reset credits as SVG.")
    parser.add_argument("--output", "-o", type=Path, default=Path("codex-reset-credits.svg"))
    parser.add_argument("--auth-path", type=Path, default=DEFAULT_AUTH_PATH)
    parser.add_argument("--timezone", default=DEFAULT_TIMEZONE)
    parser.add_argument("--sample", action="store_true", help="Render sample data without calling the API.")
    args = parser.parse_args()

    try:
        tz = ZoneInfo(args.timezone)
    except Exception as exc:
        print(f"Invalid timezone: {args.timezone}: {exc}", file=sys.stderr)
        return 2

    try:
        if args.sample:
            payload = sample_payload()
        else:
            tokens = load_tokens(args.auth_path)
            headers = build_headers(tokens)
            payload = fetch_payload(headers)
        svg = render_svg(payload, tz, datetime.now(timezone.utc))
        write_svg(args.output, svg)
        print(args.output.resolve())
        return 0
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", errors="replace")
            message = f"HTTP {exc.code}: {body}"
        except Exception:
            message = f"HTTP {exc.code}"
    except urllib.error.URLError as exc:
        message = f"Request failed: {exc}"
    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"

    write_svg(args.output, render_error_svg(message, tz))
    print(args.output.resolve())
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
