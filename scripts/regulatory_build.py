"""Assemble the Vercel root from the public allowlist and the ADK handler only."""

import json
import shutil
from pathlib import Path

import lab_build

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "infra/regulatory-agent"
OUT = ROOT / "data/regulatory-deploy"


def main():
    lab_build.main()
    if OUT.is_symlink():
        raise ValueError("Unexpected deployment link")
    public = OUT / "public"
    api = OUT / "api"
    approved = {"package.json", "package-lock.json", "vercel.json", "api/registration.js", "api/library.js"}
    approved.update("public/" + p for p in lab_build.FILES if p != "vercel.json")
    for path in OUT.rglob("*"):
        key = path.relative_to(OUT).as_posix()
        if path.is_symlink() or key not in approved | {"public", "api"}:
            raise ValueError("Unexpected deployment content")
    public.mkdir(exist_ok=True, parents=True)
    api.mkdir(exist_ok=True)
    for name in lab_build.FILES:
        if name != "vercel.json":
            shutil.copyfile(ROOT / "data/lab-public" / name, public / name)
    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(SERVER / name, OUT / name)
    handler = (SERVER / "api/registration.mjs").read_text(encoding="utf8")
    (api / "registration.js").write_text(
        handler.replace("../../../beta/", "../public/"), encoding="utf8", newline="\n"
    )
    config = json.loads((ROOT / "beta/vercel.json").read_text(encoding="utf8"))
    config["functions"] = {"api/registration.js": {"maxDuration": 35}}
    shutil.copyfile(SERVER / "api/library.mjs", api / "library.js")
    config["functions"]["api/library.js"] = {
        "includeFiles": "public/{core,supplement,regional,discovery,health,body-terms}.json"
    }
    config["installCommand"] = "npm ci --ignore-scripts --no-fund --no-audit"
    (OUT / "vercel.json").write_text(json.dumps(config), encoding="utf8")
    print("Staged", len(approved), "files including the ADK server function")


if __name__ == "__main__":
    main()
