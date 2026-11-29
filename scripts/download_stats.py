#!/usr/bin/env python3
"""Snapshot GitHub release download counts and render the README chart.

GitHub exposes only a cumulative ``download_count`` per release asset, never a
history, so the trend is built by recording one snapshot per UTC day. Each run
updates ``data/downloads.json`` and renders the light and dark SVG cards under
``images/``. The README embeds those files through raw.githubusercontent.com.

The placeholder fixture ``v0.1.0-test.1`` is kept in the data for reference but
excluded from the headline total and the chart, because its APK is not
installable.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "downloads.json"
README_FILE = ROOT / "README.md"
CHARTS = {
    "light": ROOT / "images" / "downloads-chart.svg",
    "dark": ROOT / "images" / "downloads-chart-dark.svg",
}

REPO = os.environ.get("GITHUB_REPOSITORY", "ShermanTsang/xm-tv-hub-releases")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
API = f"https://api.github.com/repos/{REPO}/releases"
PLACEHOLDER_TAGS = {"v0.1.0-test.1"}

PALETTES = {
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "text": "#1f2328",
        "muted": "#59636e",
        "grid": "#d8dee4",
        "track": "#eaeef2",
        "accent": "#0260cc",
        "accent2": "#1a7f37",
        "area": "#0260cc",
        "area_opacity": "0.12",
    },
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "grid": "#30363d",
        "track": "#21262d",
        "accent": "#58a6ff",
        "accent2": "#3fb950",
        "area": "#58a6ff",
        "area_opacity": "0.18",
    },
}

FONT = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans SC', "
    "'PingFang SC', 'Microsoft YaHei', sans-serif"
)


def api_get(url: str) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "xm-tv-hub-download-stats",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_releases() -> list[dict]:
    releases: list[dict] = []
    page = 1
    while True:
        batch = api_get(f"{API}?per_page=100&page={page}")
        if not isinstance(batch, list):
            raise SystemExit(f"unexpected GitHub API response for {REPO}: {batch!r}")
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return releases


def abi_label(asset_name: str) -> str:
    name = asset_name.lower()
    if "arm64" in name or "aarch64" in name:
        return "arm64-v8a"
    if "v7" in name or "armv7" in name or "armeabi" in name:
        return "32 位"
    return "其他"


def build_releases(raw: list[dict]) -> list[dict]:
    releases: list[dict] = []
    for release in raw:
        if release.get("draft"):
            continue
        tag = release["tag_name"]
        apk_assets = [
            asset
            for asset in release.get("assets", [])
            if asset.get("name", "").lower().endswith(".apk")
        ]
        releases.append(
            {
                "tag": tag,
                "name": release.get("name") or tag,
                "prerelease": bool(release.get("prerelease")),
                "publishedAt": release.get("published_at"),
                "placeholder": tag in PLACEHOLDER_TAGS,
                "apkDownloads": sum(asset["download_count"] for asset in apk_assets),
                "assets": [
                    {
                        "name": asset["name"],
                        "abi": abi_label(asset["name"]),
                        "downloads": asset["download_count"],
                    }
                    for asset in apk_assets
                ],
            }
        )
    releases.sort(key=lambda item: item.get("publishedAt") or "", reverse=True)
    return releases


def load_previous_data() -> dict | None:
    if not DATA_FILE.exists():
        return None
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"warning: ignoring unreadable {DATA_FILE}: {error}", file=sys.stderr)
        return None
    return data if isinstance(data, dict) else None


def previous_snapshots(previous: dict | None) -> list[dict]:
    if not previous:
        return []
    snapshots = previous.get("snapshots", [])
    return snapshots if isinstance(snapshots, list) else []


def baseline_delta(snapshots: list[dict], today: date, days: int, total: int) -> int | None:
    target = (today - timedelta(days=days)).isoformat()
    for snapshot in reversed(snapshots):
        if snapshot.get("date", "") <= target:
            return total - int(snapshot.get("apk", 0))
    return None


def number(value: int) -> str:
    return f"{value:,}"


def escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_chart(data: dict, palette_name: str, path: Path) -> None:
    palette = PALETTES[palette_name]
    snapshots = sorted(data["snapshots"], key=lambda item: item["date"])
    releases = [item for item in data["releases"] if not item["placeholder"]]
    releases.sort(key=lambda item: item.get("publishedAt") or "", reverse=True)
    releases = releases[:4]
    total = int(data["totals"]["apk"])
    updated = data["generatedAt"][:10]

    width, height = 880, 368
    chart_x0, chart_x1 = 48.0, 528.0
    chart_y0, chart_y1 = 130.0, 282.0
    bars_x0, bars_x1 = 560.0, 840.0
    bar_scale = bars_x1 - bars_x0

    # Chart scale: keep a little headroom above the largest recorded total.
    peak = max([int(item["apk"]) for item in snapshots] + [1])
    top = max(peak * 1.15, 1.0)

    parts: list[str] = []
    add = parts.append

    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="下载量趋势：各版本 APK 下载计数与累计曲线">')
    add(f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" '
        f'fill="{palette["bg"]}" stroke="{palette["border"]}"/>')

    # Header.
    add(f'<text x="40" y="42" font-family="{FONT}" font-size="20" font-weight="650" '
        f'fill="{palette["text"]}">下载量趋势</text>')
    add(f'<text x="40" y="66" font-family="{FONT}" font-size="12.5" '
        f'fill="{palette["muted"]}">GitHub Releases · APK 下载计数 · 每日更新</text>')
    add(f'<text x="840" y="48" text-anchor="end" font-family="{FONT}" font-size="34" '
        f'font-weight="700" fill="{palette["text"]}">{number(total)}</text>')
    add(f'<text x="840" y="70" text-anchor="end" font-family="{FONT}" font-size="12" '
        f'fill="{palette["muted"]}">累计下载</text>')
    add(f'<line x1="40" y1="88" x2="840" y2="88" stroke="{palette["grid"]}"/>')

    # Left panel: cumulative curve.
    add(f'<text x="40" y="112" font-family="{FONT}" font-size="13" font-weight="600" '
        f'fill="{palette["text"]}">累计下载趋势</text>')

    grid_values = [top, top / 2, 0.0]
    for value in grid_values:
        y = chart_y1 - (chart_y1 - chart_y0) * (value / top)
        add(f'<line x1="{chart_x0:g}" y1="{y:.1f}" x2="{chart_x1:g}" y2="{y:.1f}" '
            f'stroke="{palette["grid"]}" stroke-dasharray="3 4"/>')
        add(f'<text x="42" y="{y + 4:.1f}" text-anchor="end" font-family="{FONT}" '
            f'font-size="10" fill="{palette["muted"]}">{number(int(value))}</text>')

    if len(snapshots) >= 2:
        first = date.fromisoformat(snapshots[0]["date"])
        last = date.fromisoformat(snapshots[-1]["date"])
        span = max((last - first).days, 1)
        points: list[tuple[float, float]] = []
        for snapshot in snapshots:
            current = date.fromisoformat(snapshot["date"])
            x = chart_x0 + (chart_x1 - chart_x0) * ((current - first).days / span)
            y = chart_y1 - (chart_y1 - chart_y0) * (int(snapshot["apk"]) / top)
            points.append((x, y))

        line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        area = (
            f"M {points[0][0]:.1f},{chart_y1:.1f} "
            + " ".join(f"L {x:.1f},{y:.1f}" for x, y in points)
            + f" L {points[-1][0]:.1f},{chart_y1:.1f} Z"
        )
        add(f'<path d="{area}" fill="{palette["area"]}" '
            f'fill-opacity="{palette["area_opacity"]}"/>')
        add(f'<polyline points="{line}" fill="none" stroke="{palette["accent"]}" '
            f'stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
        end_x, end_y = points[-1]
        add(f'<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="4.5" '
            f'fill="{palette["accent"]}" stroke="{palette["bg"]}" stroke-width="2"/>')
        add(f'<text x="{chart_x0:g}" y="302" font-family="{FONT}" font-size="10.5" '
            f'fill="{palette["muted"]}">{snapshots[0]["date"][5:]}</text>')
        add(f'<text x="{chart_x1:g}" y="302" text-anchor="end" font-family="{FONT}" '
            f'font-size="10.5" fill="{palette["muted"]}">{snapshots[-1]["date"][5:]}</text>')
    else:
        first_snapshot = snapshots[0] if snapshots else {"date": updated, "apk": total}
        add(f'<line x1="{chart_x0:g}" y1="{chart_y1:g}" x2="{chart_x1:g}" '
            f'y2="{chart_y1:g}" stroke="{palette["accent"]}" stroke-width="2" '
            f'stroke-dasharray="5 5" stroke-linecap="round"/>')
        add(f'<text x="{chart_x0 + 8:g}" y="196" font-family="{FONT}" font-size="13" '
            f'fill="{palette["text"]}">{first_snapshot["date"]} 首次记录 '
            f'{number(int(first_snapshot["apk"]))} 次下载</text>')
        add(f'<text x="{chart_x0 + 8:g}" y="218" font-family="{FONT}" font-size="11.5" '
            f'fill="{palette["muted"]}">趋势曲线从下一次快照开始绘制</text>')

    # Right panel: per-release bars.
    add(f'<text x="560" y="112" font-family="{FONT}" font-size="13" font-weight="600" '
        f'fill="{palette["text"]}">各版本下载</text>')
    add(f'<circle cx="756" cy="107" r="3" fill="{palette["accent"]}"/>')
    add(f'<text x="764" y="111" font-family="{FONT}" font-size="10" '
        f'fill="{palette["muted"]}">arm64</text>')
    add(f'<circle cx="800" cy="107" r="3" fill="{palette["accent2"]}"/>')
    add(f'<text x="808" y="111" font-family="{FONT}" font-size="10" '
        f'fill="{palette["muted"]}">32 位</text>')

    max_release = max([int(item["apkDownloads"]) for item in releases] + [1])
    for index, release in enumerate(releases):
        row_y = 140 + index * 38
        tag = release["tag"]
        if len(tag) > 30:
            tag = tag[:29] + "…"
        add(f'<text x="{bars_x0:g}" y="{row_y}" font-family="{FONT}" font-size="12" '
            f'font-weight="600" fill="{palette["text"]}">{escape(tag)}</text>')
        add(f'<text x="{bars_x1:g}" y="{row_y}" text-anchor="end" font-family="{FONT}" '
            f'font-size="12" font-weight="600" fill="{palette["text"]}">'
            f'{number(int(release["apkDownloads"]))}</text>')

        bar_y = row_y + 8
        add(f'<rect x="{bars_x0:g}" y="{bar_y}" width="{bar_scale:g}" height="11" rx="3" '
            f'fill="{palette["track"]}"/>')

        counts: dict[str, int] = {}
        for asset in release["assets"]:
            label = asset.get("abi") or abi_label(asset["name"])
            counts[label] = counts.get(label, 0) + int(asset["downloads"])
        segment_x = bars_x0
        for label, count in counts.items():
            segment_width = bar_scale * (count / max_release)
            if segment_width <= 0:
                continue
            color = palette["accent"] if label == "arm64-v8a" else palette["accent2"]
            if label == "其他":
                color = palette["muted"]
            add(f'<rect x="{segment_x:.1f}" y="{bar_y}" width="{segment_width:.1f}" '
                f'height="11" rx="3" fill="{color}"/>')
            segment_x += segment_width

    if not releases:
        add(f'<text x="560" y="160" font-family="{FONT}" font-size="12" '
            f'fill="{palette["muted"]}">暂无可安装版本</text>')

    # Footer.
    add(f'<line x1="40" y1="316" x2="840" y2="316" stroke="{palette["grid"]}"/>')
    add(f'<text x="40" y="342" font-family="{FONT}" font-size="10.5" '
        f'fill="{palette["muted"]}">不含 R2 镜像下载与 v0.1.0-test.1 占位包 · '
        f'累计值来自 GitHub Releases</text>')
    add(f'<text x="840" y="342" text-anchor="end" font-family="{FONT}" font-size="10.5" '
        f'fill="{palette["muted"]}">更新于 {updated}</text>')
    add("</svg>")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def bump_readme_cache_key(version: str) -> None:
    if not README_FILE.exists():
        return
    text = README_FILE.read_text(encoding="utf-8")
    updated = re.sub(
        r"(images/downloads-chart(?:-dark)?\.svg\?v=)[0-9A-Za-z._-]+",
        rf"\g<1>{version}",
        text,
    )
    if updated != text:
        README_FILE.write_text(updated, encoding="utf-8")


def main() -> int:
    now = datetime.now(timezone.utc)
    today = now.date()
    releases = build_releases(fetch_releases())
    if not releases:
        print("error: the release repository has no published releases yet", file=sys.stderr)
        return 1

    installable = [item for item in releases if not item["placeholder"]]
    apk_total = sum(int(item["apkDownloads"]) for item in installable)
    all_apk_total = sum(int(item["apkDownloads"]) for item in releases)

    previous = load_previous_data()
    snapshots = previous_snapshots(previous)
    snapshots = [item for item in snapshots if item.get("date") != today.isoformat()]
    snapshots.append(
        {
            "date": today.isoformat(),
            "apk": apk_total,
            "apkAllReleases": all_apk_total,
            "byTag": {item["tag"]: int(item["apkDownloads"]) for item in releases},
        }
    )
    snapshots.sort(key=lambda item: item["date"])

    data = {
        "schemaVersion": 1,
        "repo": REPO,
        "generatedAt": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "totals": {
            "apk": apk_total,
            "apkAllReleases": all_apk_total,
        },
        "stats": {
            "total": apk_total,
            "day": baseline_delta(snapshots, today, 1, apk_total),
            "week": baseline_delta(snapshots, today, 7, apk_total),
            "month": baseline_delta(snapshots, today, 30, apk_total),
        },
        "releases": releases,
        "snapshots": snapshots,
    }

    # A rerun on the same day with unchanged counts should be a no-op, including
    # the timestamp, so the workflow does not create an empty commit.
    comparable = ("totals", "stats", "releases", "snapshots")
    if previous is not None and all(previous.get(key) == data[key] for key in comparable):
        data["generatedAt"] = previous.get("generatedAt", data["generatedAt"])

    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for palette_name, path in CHARTS.items():
        render_chart(data, palette_name, path)
    bump_readme_cache_key(today.isoformat())

    print(
        f"recorded {today} · {apk_total} installable APK downloads "
        f"({all_apk_total} including the placeholder release)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
