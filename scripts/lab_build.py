"""Stage only the public files for manual Vercel deployment."""

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "library.html",
    "library.js",
    "library.css",
    "vercel.json",
    "lab.html",
    "lab.css",
    "lab.js",
    "lab-core.mjs",
    "lab-worker.js",
)


def main():
    url = os.environ["LAB_URL"]
    public = os.environ["LAB_PUBLISHABLE_KEY"]
    if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co", url):
        raise ValueError("Expected an HTTPS Supabase origin")
    if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", public):
        raise ValueError("Only a publishable key may be used here")
    target = ROOT / "data" / "lab-public"
    target.mkdir(parents=True, exist_ok=True)
    if any(p.name not in FILES or p.is_symlink() or not p.is_file() for p in target.iterdir()):
        raise ValueError("Unexpected file in deployment folder")
    for name in FILES:
        text = (ROOT / "beta" / name).read_text(encoding="utf8")
        if name == "lab.js":
            text = text.replace("SUPABASE_URL", url).replace("PUBLISHABLE_KEY", public)
        if name == "vercel.json":
            headers = json.loads(text)["headers"][0]["headers"]
            if not any(
                h["key"] == "Content-Security-Policy" and url in h["value"] for h in headers
            ):
                raise ValueError("Update the workspace CSP for this origin")
        (target / name).write_text(text, encoding="utf8", newline="\n")
    print("Staged", len(FILES), "public files in", target)


if __name__ == "__main__":
    main()
