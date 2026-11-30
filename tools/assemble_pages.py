#!/usr/bin/env python3
"""Assemble the GitHub Pages site: the stable web flasher and the beta builds.

    python3 -I tools/assemble_pages.py OUT_DIR

The stable flasher is site/ of the checked-out commit (main). Each remote branch beta/<name>
adds its own site/ under OUT_DIR/beta/<name>/, so that users can test a feature before it is
merged. OUT_DIR/beta/index.json lists them for the stable page: [{name, branch, title, issue}],
read from the branch's site/beta.json. A branch that is deleted or merged is gone at the next
deployment. Only main can deploy (github-pages environment), so the beta pages are built here
and not by a workflow of the beta branch (docs/DEVELOPING.md, "Beta builds").
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")


def git(*args, binary=False):
    out = subprocess.run(["git", "-C", ROOT, *args], check=True, capture_output=True).stdout
    return out if binary else out.decode()


def beta_branches():
    refs = git("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/beta/")
    for ref in refs.split():
        name = ref.split("/", 2)[2]
        if NAME.match(name):
            yield name, ref
        else:
            print(f"skip {ref}: the name must match {NAME.pattern}")


def extract_site(ref, dest):
    """Write the site/ folder of `ref` to `dest`. Returns False when the branch has none."""
    try:
        data = git("archive", "--format=tar", ref, "site", binary=True)
    except subprocess.CalledProcessError:
        return False
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for m in tar.getmembers():
            if not m.isfile() or not m.name.startswith("site/") or ".." in m.name.split("/"):
                continue
            path = os.path.join(dest, m.name[len("site/"):])
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(tar.extractfile(m).read())
    return True


def main(out):
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(os.path.join(ROOT, "site"), out)
    os.makedirs(os.path.join(out, "beta"), exist_ok=True)
    index = []
    for name, ref in beta_branches():
        dest = os.path.join(out, "beta", name)
        if not extract_site(ref, dest):
            print(f"skip {ref}: no site/ folder")
            continue
        info = {}
        try:
            with open(os.path.join(dest, "beta.json"), encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            pass
        title = info.get("title") if isinstance(info.get("title"), dict) else {}
        issue = info.get("issue") if isinstance(info.get("issue"), int) else None
        index.append({"name": name, "branch": ref.split("/", 1)[1],
                      "title": {k: str(title.get(k, name)) for k in ("en", "fr")}, "issue": issue})
        print(f"beta/{name}: from {ref}")
    with open(os.path.join(out, "beta", "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print(f"{len(index)} beta build(s)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
