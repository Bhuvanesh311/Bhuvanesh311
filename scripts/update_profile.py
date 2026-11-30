"""Refresh assets/stats.svg and the repo list in README.md from the GitHub API."""
import json, os, re, urllib.request
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path

USER = os.getenv("GH_USER", "Bhuvanesh311")


def get(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def fetch_repos():
    repos, page = [], 1
    while True:
        batch = get(f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def stats_svg(user, repos, today):
    own = [r for r in repos if not r["fork"]]
    cards = [("Public Repos", user["public_repos"]),
             ("Total Stars", sum(r["stargazers_count"] for r in own)),
             ("Followers", user["followers"])]
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="230" viewBox="0 0 800 230" font-family="Segoe UI,Arial,sans-serif">',
         '<rect width="800" height="230" rx="14" fill="#0d1117"/>']
    for i, (label, value) in enumerate(cards):
        x = 140 + i * 260
        s.append(f'<text x="{x}" y="58" text-anchor="middle" font-size="34" font-weight="700" fill="#38bdf8">{value}</text>')
        s.append(f'<text x="{x}" y="84" text-anchor="middle" font-size="14" fill="#8b949e">{label}</text>')
    # Share is by number of repos per primary language, not by lines of code.
    langs = Counter(r["language"] for r in own if r["language"])
    top, total = langs.most_common(4), sum(langs.values())
    s.append('<text x="40" y="125" font-size="14" fill="#c9d1d9">Primary language by repository</text>')
    for i, (name, n) in enumerate(top):
        y, pct = 148 + i * 18, n / total * 100
        s.append(f'<text x="40" y="{y}" font-size="12" fill="#c9d1d9">{escape(name)}</text>')
        s.append(f'<rect x="170" y="{y-9}" width="{pct*5:.1f}" height="9" rx="4" fill="#38bdf8"><animate attributeName="width" from="0" to="{pct*5:.1f}" dur="1.2s"/></rect>')
        s.append(f'<text x="690" y="{y}" font-size="12" fill="#8b949e">{pct:.0f}%</text>')
    s.append(f'<text x="760" y="218" text-anchor="end" font-size="10" fill="#6e7681">Updated {today}</text></svg>')
    return "\n".join(s)


def repo_list(repos):
    picked = [r for r in repos if not r["fork"] and not r["archived"] and r["name"].lower() != USER.lower()]
    picked.sort(key=lambda r: r["pushed_at"] or "", reverse=True)
    lines = []
    for r in picked[:5]:
        desc = " ".join((r["description"] or "").split())
        desc = escape(desc, quote=False)
        lines.append(f'- [**{r["name"]}**]({r["html_url"]})' + (f": {desc}" if desc else "")
                     + f' · `{(r["pushed_at"] or "")[:10]}`')
    return "\n".join(lines) or "_No public repositories yet._"


def replace_block(text, body):
    pattern = r"(<!-- REPOS:START -->\n).*?(\n<!-- REPOS:END -->)"
    new, count = re.subn(pattern, lambda m: m[1] + body + m[2], text, flags=re.S)
    if count != 1:
        raise SystemExit("README.md must contain exactly one REPOS marker block")
    return new


def main():
    user, repos = get(f"https://api.github.com/users/{USER}"), fetch_repos()
    Path("assets").mkdir(exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%d %b %Y")
    Path("assets/stats.svg").write_text(stats_svg(user, repos, today), encoding="utf-8")
    readme = Path("README.md")
    readme.write_text(replace_block(readme.read_text(encoding="utf-8"), repo_list(repos)), encoding="utf-8")


if __name__ == "__main__":
    main()
