"""Generate DarkTech SVG stats and language cards for Adrian9742's GitHub profile."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"
QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER) {
      totalCount
      nodes {
        isPrivate
        isFork
        stargazerCount
        defaultBranchRef {
          target {
            ... on Commit {
              history {
                totalCount
              }
            }
          }
        }
        languages(first: 15, orderBy: {field: SIZE, direction: DESC}) {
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

LANG_COLORS = {
    "TypeScript": "#38BDF8",
    "Python": "#34D399",
    "CSS": "#A78BFA",
    "JavaScript": "#FBBF24",
    "HTML": "#FB7185",
    "PLpgSQL": "#60A5FA",
    "Rust": "#F97316",
    "PowerShell": "#818CF8",
}


def fetch_github_stats(login: str, token: str) -> dict:
    """Query GitHub GraphQL API for aggregate repository, commit, and language data."""
    payload = json.dumps({"query": QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "adrian9742-profile-cards",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")
    return data["data"]["user"]["repositories"]


def aggregate_metrics(repos_data: dict) -> dict:
    """Compute aggregate metrics without exposing private repository names."""
    nodes = repos_data.get("nodes") or []
    total_repos = repos_data.get("totalCount", len(nodes))
    public_count = sum(1 for r in nodes if not r.get("isPrivate"))
    private_count = sum(1 for r in nodes if r.get("isPrivate"))
    total_stars = sum(int(r.get("stargazerCount") or 0) for r in nodes)

    total_commits = 0
    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}

    for repo in nodes:
        branch_ref = repo.get("defaultBranchRef") or {}
        target = branch_ref.get("target") or {}
        history = target.get("history") or {}
        total_commits += int(history.get("totalCount") or 0)

        for edge in (repo.get("languages") or {}).get("edges") or []:
            size = int(edge.get("size") or 0)
            node = edge.get("node") or {}
            name = node.get("name")
            if not name or size <= 0:
                continue
            lang_bytes[name] = lang_bytes.get(name, 0) + size
            if name not in lang_colors:
                lang_colors[name] = LANG_COLORS.get(name) or node.get("color") or "#94A3B8"

    sorted_langs = sorted(lang_bytes.items(), key=lambda item: item[1], reverse=True)
    total_bytes = sum(lang_bytes.values())

    return {
        "total_repos": total_repos,
        "public_count": public_count,
        "private_count": private_count,
        "total_stars": total_stars,
        "total_commits": total_commits,
        "total_bytes": total_bytes,
        "lang_count": len(sorted_langs),
        "languages": [
            {
                "name": name,
                "bytes": size,
                "pct": (size / total_bytes * 100.0) if total_bytes else 0.0,
                "color": LANG_COLORS.get(name) or lang_colors.get(name, "#94A3B8"),
            }
            for name, size in sorted_langs
        ],
    }


def format_mb(num_bytes: int) -> str:
    """Format byte volume concisely in MB or KB."""
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.2f} MB"
    return f"{num_bytes / 1_000:.0f} KB"


def render_stats_svg(metrics: dict, updated_label: str) -> str:
    """Render the DarkTech Engineering Telemetry SVG card (580x250)."""
    commits_str = f"{metrics['total_commits']:,}"
    repos_str = f"{metrics['total_repos']}"
    repos_sub = f"{metrics['public_count']} public · {metrics['private_count']} private"
    volume_str = format_mb(metrics["total_bytes"])
    langs_sub = f"{metrics['lang_count']} languages indexed"
    stars_str = f"{metrics['total_stars']}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="580" height="250" viewBox="0 0 580 250" role="img" aria-label="Engineering Telemetry Card">
  <defs>
    <linearGradient id="card-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#090D16"/>
      <stop offset="100%" stop-color="#0D1117"/>
    </linearGradient>
    <linearGradient id="top-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#34D399"/>
    </linearGradient>
    <clipPath id="card-clip">
      <rect x="1" y="1" width="578" height="248" rx="14"/>
    </clipPath>
    <style>
      .sans {{ font-family: ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: ui-monospace, 'Cascadia Code', 'Fira Code', SFMono-Regular, Menlo, Consolas, monospace; }}
      @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.4; }} }}
      .dot {{ animation: pulse 2.4s ease-in-out infinite; }}
    </style>
  </defs>

  <g clip-path="url(#card-clip)">
    <rect x="0" y="0" width="580" height="250" fill="url(#card-bg)"/>
    <rect x="0" y="0" width="580" height="3" fill="url(#top-bar)"/>

    <!-- Header -->
    <text x="26" y="38" class="mono" font-size="12" font-weight="700" fill="#38BDF8" letter-spacing="1.1">ENGINEERING TELEMETRY</text>
    <text x="26" y="56" class="sans" font-size="11.5" fill="#94A3B8">Métricas agregadas · Public &amp; Private repos</text>

    <rect x="448" y="23" width="106" height="24" rx="12" fill="#111827" stroke="#1E293B"/>
    <circle cx="463" cy="35" r="3.5" fill="#34D399" class="dot"/>
    <text x="473" y="39" class="mono" font-size="10.5" fill="#CBD5E1">ALL REPOS</text>

    <!-- KPI Grid 2x2 -->
    <!-- Tile 1: Commits -->
    <g transform="translate(26, 74)">
      <rect x="0" y="0" width="256" height="66" rx="10" fill="#111827" stroke="#1F2937"/>
      <text x="16" y="23" class="mono" font-size="10.5" fill="#94A3B8">TOTAL COMMITS (MAIN)</text>
      <text x="16" y="50" class="sans" font-size="24" font-weight="800" fill="#F8FAFC">{html.escape(commits_str)}</text>
      <text x="240" y="48" text-anchor="end" class="mono" font-size="11" fill="#38BDF8">default branches</text>
      <circle cx="234" cy="22" r="4" fill="#38BDF8"/>
    </g>

    <!-- Tile 2: Repositories -->
    <g transform="translate(298, 74)">
      <rect x="0" y="0" width="256" height="66" rx="10" fill="#111827" stroke="#1F2937"/>
      <text x="16" y="23" class="mono" font-size="10.5" fill="#94A3B8">REPOSITÓRIOS / REPOS</text>
      <text x="16" y="50" class="sans" font-size="24" font-weight="800" fill="#F8FAFC">{html.escape(repos_str)}</text>
      <text x="240" y="48" text-anchor="end" class="mono" font-size="11" fill="#34D399">{html.escape(repos_sub)}</text>
      <circle cx="234" cy="22" r="4" fill="#34D399"/>
    </g>

    <!-- Tile 3: Code Volume -->
    <g transform="translate(26, 152)">
      <rect x="0" y="0" width="256" height="66" rx="10" fill="#111827" stroke="#1F2937"/>
      <text x="16" y="23" class="mono" font-size="10.5" fill="#94A3B8">CÓDIGO INDEXADO / SOURCE</text>
      <text x="16" y="50" class="sans" font-size="22" font-weight="800" fill="#F8FAFC">{html.escape(volume_str)}</text>
      <text x="240" y="48" text-anchor="end" class="mono" font-size="10.5" fill="#A78BFA">{html.escape(langs_sub)}</text>
      <circle cx="234" cy="22" r="4" fill="#A78BFA"/>
    </g>

    <!-- Tile 4: Focus / Stars -->
    <g transform="translate(298, 152)">
      <rect x="0" y="0" width="256" height="66" rx="10" fill="#111827" stroke="#1F2937"/>
      <text x="16" y="23" class="mono" font-size="10.5" fill="#94A3B8">CORE STACK · STARS</text>
      <text x="16" y="49" class="sans" font-size="16" font-weight="700" fill="#F8FAFC">TS · Python · Rust</text>
      <text x="240" y="49" text-anchor="end" class="mono" font-size="12" fill="#FBBF24">★ {html.escape(stars_str)}</text>
      <circle cx="234" cy="22" r="4" fill="#FBBF24"/>
    </g>

    <!-- Footer -->
    <text x="26" y="237" class="mono" font-size="10" fill="#64748B">GitHub GraphQL API · Auto-updated {html.escape(updated_label)}</text>
    <text x="554" y="237" text-anchor="end" class="mono" font-size="10" fill="#64748B">@Adrian9742</text>
  </g>

  <rect x="1" y="1" width="578" height="248" rx="14" fill="none" stroke="#30363D" stroke-width="1.2"/>
</svg>
"""


def render_langs_svg(metrics: dict, updated_label: str) -> str:
    """Render the DarkTech Language Radar SVG card (580x250)."""
    langs = metrics["languages"]
    top5 = langs[:5]
    others_pct = max(0.0, 100.0 - sum(item["pct"] for item in top5))

    items = [
        {"name": item["name"], "pct": item["pct"], "color": item["color"]}
        for item in top5
    ]
    if others_pct >= 0.05:
        items.append(
            {
                "name": "SQL, Rust &amp; More",
                "pct": others_pct,
                "color": "#F97316",
                "is_raw": True,
            }
        )

    bar_width = 528.0
    x_cursor = 26.0
    bar_segments = []
    for idx, item in enumerate(items):
        seg_w = (item["pct"] / 100.0) * bar_width
        if idx == len(items) - 1:
            seg_w = max(4.0, 26.0 + bar_width - x_cursor)
        else:
            seg_w = max(4.0, seg_w)
        bar_segments.append(
            f'<rect x="{x_cursor:.2f}" y="82" width="{seg_w:.2f}" height="12" fill="{item["color"]}" stroke="#090D16" stroke-width="1.5"/>'
        )
        x_cursor += seg_w

    rows_svg = []
    for idx, item in enumerate(items):
        col = idx % 2
        row = idx // 2
        gx = 26 + col * 272
        gy = 114 + row * 38
        label = item["name"] if item.get("is_raw") else html.escape(item["name"])
        pct_str = f"{item['pct']:.1f}%"
        fill_w = max(8.0, min(234.0, (item["pct"] / 100.0) * 234.0))

        rows_svg.append(
            f"""    <g transform="translate({gx}, {gy})">
      <circle cx="6" cy="8" r="4.5" fill="{item['color']}"/>
      <text x="18" y="12" class="sans" font-size="12.5" font-weight="600" fill="#E2E8F0">{label}</text>
      <text x="252" y="12" text-anchor="end" class="mono" font-size="12" fill="#94A3B8">{pct_str}</text>
      <rect x="18" y="20" width="234" height="5" rx="2.5" fill="#1E293B"/>
      <rect x="18" y="20" width="{fill_w:.1f}" height="5" rx="2.5" fill="{item['color']}"/>
    </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="580" height="250" viewBox="0 0 580 250" role="img" aria-label="Language Radar Card">
  <defs>
    <linearGradient id="card-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#090D16"/>
      <stop offset="100%" stop-color="#0D1117"/>
    </linearGradient>
    <linearGradient id="top-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#A78BFA"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>
    <clipPath id="card-clip">
      <rect x="1" y="1" width="578" height="248" rx="14"/>
    </clipPath>
    <clipPath id="bar-clip">
      <rect x="26" y="82" width="528" height="12" rx="6"/>
    </clipPath>
    <style>
      .sans {{ font-family: ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: ui-monospace, 'Cascadia Code', 'Fira Code', SFMono-Regular, Menlo, Consolas, monospace; }}
    </style>
  </defs>

  <g clip-path="url(#card-clip)">
    <rect x="0" y="0" width="580" height="250" fill="url(#card-bg)"/>
    <rect x="0" y="0" width="580" height="3" fill="url(#top-bar)"/>

    <!-- Header -->
    <text x="26" y="38" class="mono" font-size="12" font-weight="700" fill="#A78BFA" letter-spacing="1.1">LANGUAGE RADAR</text>
    <text x="26" y="56" class="sans" font-size="11.5" fill="#94A3B8">Distribuição real de código · {metrics['total_repos']} repositórios</text>

    <rect x="444" y="23" width="110" height="24" rx="12" fill="#111827" stroke="#1E293B"/>
    <text x="499" y="39" text-anchor="middle" class="mono" font-size="10.5" fill="#CBD5E1">{html.escape(format_mb(metrics['total_bytes']))}</text>

    <!-- Stacked distribution bar -->
    <g clip-path="url(#bar-clip)">
      {"".join(bar_segments)}
    </g>

    <!-- Language breakdown -->
{chr(10).join(rows_svg)}

    <!-- Footer -->
    <text x="26" y="237" class="mono" font-size="10" fill="#64748B">Includes Rust (Tauri v2) &amp; PLpgSQL · Updated {html.escape(updated_label)}</text>
  </g>

  <rect x="1" y="1" width="578" height="248" rx="14" fill="none" stroke="#30363D" stroke-width="1.2"/>
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate DarkTech SVG cards for GitHub profile.")
    parser.add_argument("--login", default="Adrian9742", help="GitHub username")
    parser.add_argument(
        "--out-dir",
        default=str(Path(__file__).resolve().parent.parent / "assets"),
        help="Output directory for generated SVGs",
    )
    parser.add_argument(
        "--require-private",
        action="store_true",
        help="Skip overwriting if private repositories are not visible to the token",
    )
    args = parser.parse_args()

    token = (
        os.environ.get("PROFILE_STATS_TOKEN")
        or os.environ.get("GH_TOKEN")
        or os.environ.get("GITHUB_TOKEN")
    )
    if not token:
        print("Error: set PROFILE_STATS_TOKEN, GH_TOKEN, or GITHUB_TOKEN.", file=sys.stderr)
        return 1

    try:
        repos_data = fetch_github_stats(args.login, token)
    except urllib.error.URLError as exc:
        print(f"Network error contacting GitHub API: {exc}", file=sys.stderr)
        return 1

    metrics = aggregate_metrics(repos_data)
    if args.require_private and metrics["private_count"] == 0:
        print(
            "Skipping update: token has no access to private repositories "
            "(configure PROFILE_STATS_TOKEN secret to enable automatic private stats).",
            file=sys.stderr,
        )
        return 0

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    updated_label = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    (out_dir / "stats-card.svg").write_text(
        render_stats_svg(metrics, updated_label), encoding="utf-8"
    )
    (out_dir / "langs-card.svg").write_text(
        render_langs_svg(metrics, updated_label), encoding="utf-8"
    )

    print(
        f"Generated cards for {args.login}: {metrics['total_repos']} repos "
        f"({metrics['public_count']} public, {metrics['private_count']} private), "
        f"{metrics['total_commits']} commits, {format_mb(metrics['total_bytes'])}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
