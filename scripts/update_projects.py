"""Rebuild the project list in README.md from the owner's public GitHub repos.

Repos in projects.json "custom" come first, in that order, with their own text.
Every other public repo follows, newest push first, using its GitHub
description, website and languages. Forks, archived repos, the profile repo
and anything in "hide" are left out.
"""
import html
import json
import os
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- projects:start -->", "<!-- projects:end -->"


def get(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def fetch_repos(owner):
    repos, page = [], 1
    while True:
        batch = get(f"https://api.github.com/users/{owner}/repos?type=owner&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def select(repos, owner, config):
    hide = {n.lower() for n in config["hide"]} | {owner.lower()}
    order = {name: i for i, name in enumerate(config["custom"])}
    keep = [r for r in repos if not (r["private"] or r["fork"] or r["archived"] or r["name"].lower() in hide)]
    keep.sort(key=lambda r: r["pushed_at"] or "", reverse=True)
    keep.sort(key=lambda r: order.get(r["name"], len(order)))
    return keep


def plain(text):
    """Keep a repo description on one line and stop it acting as markup."""
    return re.sub(r"([\\`*_\[\]|])", r"\\\1", html.escape(" ".join(text.split()), quote=False))


def render(repo, custom, languages):
    title = custom.get("title") or re.sub(r"[-_]+", " ", repo["name"]).strip()
    head = f"### [{plain(title)}]({repo['html_url']})"
    demo = custom.get("demo") or repo["homepage"] or ""
    if re.fullmatch(r"https?://[^\s()<>]+", demo):
        head += f" · [live demo]({demo})"
        if custom.get("note"):
            head += f" ({custom['note']})"
    text = custom.get("text") or plain(repo["description"] or "")
    tech = " ".join(f"`{t}`" for t in custom.get("tech") or languages(repo))
    return head + "\n" + "<br>\n".join(x for x in (text, tech) if x)


def main():
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "ChayanNEO")
    config = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
    repos = select(fetch_repos(owner), owner, config)
    if not repos:
        raise SystemExit("No public repos returned; README left unchanged.")
    languages = lambda r: list(get(r["languages_url"]))[:4]
    body = "\n\n".join(render(r, config["custom"].get(r["name"], {}), languages) for r in repos)
    path = ROOT / "README.md"
    readme = path.read_text(encoding="utf-8")
    if readme.count(START) != 1 or readme.count(END) != 1:
        raise SystemExit("README.md must contain each project marker exactly once.")
    before, rest = readme.split(START)
    after = rest.split(END)[1]
    path.write_text(f"{before}{START}\n{body}\n{END}{after}", encoding="utf-8", newline="\n")
    print("Listed:", ", ".join(r["name"] for r in repos))


if __name__ == "__main__":
    main()
