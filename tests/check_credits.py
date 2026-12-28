"""Every credit of tools/credits.py is where CLAUDE.md "Permanent rule: credits" wants it.

  python3 -I tests/check_credits.py
"""
import json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from credits import CREDITS

def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()

fails = []

def expect(name, ok):
    if not ok:
        fails.append(name)
    print(("PASS " if ok else "FAIL ") + name)

readme = read("README.md")
headings = [l for l in readme.splitlines() if l.startswith("## ")]
expect("README: Credits is the first section", headings[:1] == ["## Credits"])
section = readme.split("## Credits", 1)[-1].split("\n## ", 1)[0]
changelog = read("CHANGELOG.md")
cards = [p for p in json.loads(read("site/patches.json"))["patches"].values() if len(p["provides"]) == 1]

for c in CREDITS:
    who, link = c["login"], f"https://github.com/{c['login']}"
    expect(f"{who}: README Credits", link in section)
    expect(f"{who}: introduction of {c['doc']}", link in read(c["doc"]).split("\n## ", 1)[0])
    expect(f"{who}: CHANGELOG", link in changelog)
    expect(f"{who}: web flasher card of {c['feature']}",
           any(c["feature"] in p.get("features", p["provides"]) and (who, c["role"]) in [(x["login"], x["role"]) for x in p.get("credits", [])]
               for p in cards))
expect("web flasher: the page draws the credits", "p.credits" in read("site/app.js")
       and 'class="mod-credit"' in read("site/index.html"))

for page in ("site/index.html", "site/fr/index.html"):   # the list that is there without JavaScript
    html = read(page)
    for c in CREDITS:
        if any(c["feature"] in p.get("features", p["provides"]) for p in cards):
            expect(f"{c['login']}: {page} without JavaScript", f'href="https://github.com/{c["login"]}"' in html)

print("FAILED" if fails else "ALL PASS")
sys.exit(1 if fails else 0)
