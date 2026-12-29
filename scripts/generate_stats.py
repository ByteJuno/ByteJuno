#!/usr/bin/env python3
"""Generate self-hosted dual-theme (dark & light) GitHub stats SVGs for ByteJuno."""

from __future__ import annotations

import html
import json
import os
import subprocess
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "ByteJuno")
EXCLUDED_REPOS = {USERNAME, "Eta", "coloros_gms_extreme_fix"}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
    }
    pullRequests {
      totalCount
    }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      nodes {
        name
        isFork
        isArchived
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "base_fill": "#0d1117",
        "grad_start": "#0d1117",
        "grad_end": "#111824",
        "tile_fill": "#161b22",
        "tile_stroke": "#263041",
        "border": "#30363d",
        "eyebrow": "#94a3b8",
        "muted": "#64748b",
        "label": "#8b949e",
        "value": "#f8fafc",
        "lang_name": "#e2e8f0",
        "lang_pct": "#94a3b8",
        "bar_bg": "#1e293b",
        "emerald": "#34d399",
        "cyan": "#38bdf8",
        "indigo": "#818cf8",
        "amber": "#fbbf24",
        "fallback_lang": "#64748b",
        "other_lang": "#475569",
    },
    "light": {
        "base_fill": "#f8fafc",
        "grad_start": "#ffffff",
        "grad_end": "#f1f5f9",
        "tile_fill": "#ffffff",
        "tile_stroke": "#e2e8f0",
        "border": "#d0d7de",
        "eyebrow": "#475569",
        "muted": "#64748b",
        "label": "#64748b",
        "value": "#0f172a",
        "lang_name": "#1e293b",
        "lang_pct": "#475569",
        "bar_bg": "#e2e8f0",
        "emerald": "#059669",
        "cyan": "#0284c7",
        "indigo": "#4f46e5",
        "amber": "#d97706",
        "fallback_lang": "#64748b",
        "other_lang": "#94a3b8",
    },
}


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def fetch_stats(token: str) -> dict:
    payload = json.dumps({
        "query": GRAPHQL_QUERY,
        "variables": {"login": USERNAME},
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ByteJuno-profile-stats",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")

    user = data["data"]["user"]
    repos = user["repositories"]["nodes"]
    total_stars = sum(r["stargazerCount"] for r in repos)
    total_forks = sum(r["forkCount"] for r in repos)
    commits_1y = user["contributionsCollection"]["totalCommitContributions"]
    total_prs = user["pullRequests"]["totalCount"]

    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}
    for r in repos:
        if r["isFork"] or r["isArchived"] or r["name"] in EXCLUDED_REPOS:
            continue
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_bytes[name] = lang_bytes.get(name, 0) + edge["size"]
            if edge["node"].get("color"):
                lang_colors[name] = edge["node"]["color"]

    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda kv: -kv[1])
    top_langs = []
    if len(ranked) <= 6:
        for name, size in ranked:
            top_langs.append((name, size * 100.0 / total_bytes, lang_colors.get(name)))
    else:
        for name, size in ranked[:5]:
            top_langs.append((name, size * 100.0 / total_bytes, lang_colors.get(name)))
        other_size = sum(size for _, size in ranked[5:])
        top_langs.append(("Other", other_size * 100.0 / total_bytes, None))

    return {
        "stars": total_stars,
        "commits": commits_1y,
        "prs": total_prs,
        "forks": total_forks,
        "languages": top_langs,
    }


def fmt_num(n: int) -> str:
    return f"{n:,}"


def render_svg(stats: dict, mode: str) -> str:
    t = THEMES[mode]
    metrics = [
        ("TOTAL STARS", fmt_num(stats["stars"]), t["emerald"], 24, 54),
        ("COMMITS (1Y)", fmt_num(stats["commits"]), t["cyan"], 226, 54),
        ("PULL REQUESTS", fmt_num(stats["prs"]), t["indigo"], 24, 118),
        ("TOTAL FORKS", fmt_num(stats["forks"]), t["amber"], 226, 118),
    ]

    metric_tiles = []
    for label, value, accent, x, y in metrics:
        metric_tiles.append(
            f"""  <g>
    <rect x="{x}" y="{y}" width="190" height="52" rx="10" fill="{t['tile_fill']}" stroke="{t['tile_stroke']}" stroke-width="1"/>
    <rect x="{x + 12}" y="{y + 13}" width="3" height="26" rx="1.5" fill="{accent}"/>
    <text x="{x + 25}" y="{y + 21}" fill="{t['label']}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="9.5" font-weight="600" letter-spacing="0.6">{label}</text>
    <text x="{x + 25}" y="{y + 42}" fill="{t['value']}" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="18.5" font-weight="700">{value}</text>
  </g>"""
        )

    # Segmented language bar (x=484, y=54, width=392, height=10)
    bar_x = 484.0
    bar_y = 56
    bar_w = 392.0
    bar_h = 10
    langs = stats["languages"]
    raw_widths = [max(4.0, bar_w * pct / 100.0) for _, pct, _ in langs]
    scale = bar_w / sum(raw_widths) if raw_widths else 1.0
    seg_widths = [w * scale for w in raw_widths]

    bar_rects = []
    cur_x = bar_x
    for idx, ((name, pct, color), w) in enumerate(zip(langs, seg_widths)):
        fill = color or (t["other_lang"] if name == "Other" else t["fallback_lang"])
        draw_w = (bar_x + bar_w - cur_x) if idx == len(langs) - 1 else max(1.0, w - 1.5)
        bar_rects.append(
            f'    <rect x="{cur_x:.2f}" y="{bar_y}" width="{draw_w:.2f}" height="{bar_h}" fill="{fill}"/>'
        )
        cur_x += w

    # 2 columns x 3 rows legend
    legend_items = []
    col_x = [484, 690]
    pct_x = [668, 876]
    row_y = [97, 127, 157]
    for idx, (name, pct, color) in enumerate(langs[:6]):
        col = idx // 3
        row = idx % 3
        fill = color or (t["other_lang"] if name == "Other" else t["fallback_lang"])
        cx = col_x[col]
        px = pct_x[col]
        ry = row_y[row]
        safe_name = html.escape(name)
        legend_items.append(
            f"""  <g>
    <circle cx="{cx + 5}" cy="{ry - 4}" r="4" fill="{fill}"/>
    <text x="{cx + 16}" y="{ry}" fill="{t['lang_name']}" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="12.5" font-weight="500">{safe_name}</text>
    <text x="{px}" y="{ry}" text-anchor="end" fill="{t['lang_pct']}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11.5">{pct:.1f}%</text>
  </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="186" viewBox="0 0 900 186" fill="none" role="img" aria-label="{USERNAME} GitHub activity and top languages">
  <defs>
    <linearGradient id="card-grad-{mode}" x1="0" y1="0" x2="440" y2="186" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['grad_start']}"/>
      <stop offset="100%" stop-color="{t['grad_end']}"/>
    </linearGradient>
    <clipPath id="bar-clip-{mode}">
      <rect x="{int(bar_x)}" y="{bar_y}" width="{int(bar_w)}" height="{bar_h}" rx="5"/>
    </clipPath>
  </defs>

  <!-- Left panel: GitHub Activity -->
  <rect x="0.5" y="0.5" width="440" height="185" rx="14" fill="{t['base_fill']}"/>
  <rect x="0.5" y="0.5" width="440" height="185" rx="14" fill="url(#card-grad-{mode})"/>
  <rect x="24" y="1" width="92" height="2" rx="1" fill="{t['emerald']}" fill-opacity="0.8"/>
  <circle cx="30" cy="30" r="3.5" fill="{t['emerald']}"/>
  <text x="41" y="34" fill="{t['eyebrow']}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10.5" font-weight="600" letter-spacing="0.9">GITHUB ACTIVITY</text>
  <text x="416" y="34" text-anchor="end" fill="{t['muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10.5">@{USERNAME}</text>
{chr(10).join(metric_tiles)}
  <rect x="0.5" y="0.5" width="440" height="185" rx="14" stroke="{t['border']}" stroke-width="1" fill="none"/>

  <!-- Right panel: Top Languages -->
  <rect x="459.5" y="0.5" width="440" height="185" rx="14" fill="{t['base_fill']}"/>
  <rect x="459.5" y="0.5" width="440" height="185" rx="14" fill="url(#card-grad-{mode})"/>
  <rect x="484" y="1" width="92" height="2" rx="1" fill="{t['cyan']}" fill-opacity="0.8"/>
  <circle cx="490" cy="30" r="3.5" fill="{t['cyan']}"/>
  <text x="501" y="34" fill="{t['eyebrow']}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10.5" font-weight="600" letter-spacing="0.9">TOP LANGUAGES</text>
  <text x="876" y="34" text-anchor="end" fill="{t['muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10.5">Original repos</text>

  <rect x="{int(bar_x)}" y="{bar_y}" width="{int(bar_w)}" height="{bar_h}" rx="5" fill="{t['bar_bg']}"/>
  <g clip-path="url(#bar-clip-{mode})">
{chr(10).join(bar_rects)}
  </g>
{chr(10).join(legend_items)}
  <rect x="459.5" y="0.5" width="440" height="185" rx="14" stroke="{t['border']}" stroke-width="1" fill="none"/>
</svg>
"""


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    stats = fetch_stats(get_token())
    for mode in ("dark", "light"):
        (assets / f"stats-{mode}.svg").write_text(render_svg(stats, mode), encoding="utf-8")
    print(f"Generated stats SVGs: stars={stats['stars']}, commits={stats['commits']}, prs={stats['prs']}, forks={stats['forks']}")


if __name__ == "__main__":
    main()
