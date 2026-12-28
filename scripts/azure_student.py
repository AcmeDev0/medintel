"""Prepare an empty MedIntel staging group from Azure Cloud Shell (Bash)."""

import argparse
import json
import re
import shutil
import subprocess
import time
from uuid import UUID

GROUP = "rg-medintel-staging"
REGION = "germanywestcentral"


def azure(*args):
    cli = shutil.which("az")
    if not cli:
        raise ValueError("Run in Azure Cloud Shell (Bash) with the Azure CLI.")
    result = subprocess.run(  # noqa: S603 - fixed arguments and a validated subscription UUID
        [cli, *args, "--only-show-errors", "--output", "json"],
        check=True, capture_output=True, text=True, timeout=90,
    )
    return json.loads(result.stdout)


def student_id(subscription):
    sid = str(UUID(subscription))
    info = azure("rest", "--method", "get", "--url",
                 f"https://management.azure.com/subscriptions/{sid}?api-version=2022-12-01")
    policy = info.get("subscriptionPolicies") or {}
    if (info.get("subscriptionId", "").lower() != sid
            or info.get("state") != "Enabled"
            or policy.get("spendingLimit") != "On"
            or not re.fullmatch(r"AzureForStudents(?:_\d{4}-\d{2}-\d{2})?",
                                policy.get("quotaId") or "", re.I)):
        raise ValueError("Cannot verify an enabled Azure for Students offer with spending limit on.")
    return sid


def prepare(subscription, apply=False):
    sid = student_id(subscription)
    target = ("--subscription", sid, "--name", GROUP)
    exists = azure("group", "exists", *target)
    if exists is True:
        group = azure("group", "show", *target)
    elif exists is False:
        if not apply:
            return f"Preview only. Would create empty {GROUP} in {REGION}."
        group = azure("group", "create", *target, "--location", REGION,
                      "--tags", "project=medintel", "environment=staging")
    else:
        raise ValueError("Unknown resource group state.")
    tags = group.get("tags") or {}
    if (group.get("location") != REGION or tags.get("project") != "medintel"
            or tags.get("environment") != "staging"):
        raise ValueError("Unexpected group configuration. Inspect in Azure.")
    return f"Verified {GROUP} in {REGION}. No services deployed."


def verify_execution(subscription, execution, digest):
    """Read one specific run. Never start or retry a job from this command."""
    if not re.fullmatch(r"medintel-smoke-[a-z0-9-]+", execution):
        raise ValueError("Expected a MedIntel staging execution name.")
    if not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Expected the tested image digest without its prefix.")
    sid = student_id(subscription)
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        run = azure("containerapp", "job", "execution", "show", "--subscription", sid,
                    "-g", GROUP, "-n", "medintel-smoke", "--job-execution-name", execution)
        if run.get("name") != execution:
            raise ValueError("Azure returned a different execution.")
        properties = run.get("properties") or {}
        status = properties.get("status")
        if status == "Succeeded":
            containers = (properties.get("template") or {}).get("containers") or []
            if (len(containers) != 1
                    or containers[0].get("image") != f"ghcr.io/acmedev0/medintel@sha256:{digest}"
                    or containers[0].get("command") != ["python", "-m", "scripts.staging_smoke"]
                    or containers[0].get("args")):
                raise ValueError("Cannot confirm the tested image and smoke command.")
            return f"{execution} succeeded for sha256:{digest}."
        if status not in {"Processing", "Running", "Pending"}:
            raise ValueError(f"Execution has not passed. Azure status {status!r}.")
        time.sleep(5)
    raise ValueError("Timed out. Inspect the existing execution before launching another.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subscription", help="Azure for Students subscription UUID")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Create the group if absent")
    mode.add_argument("--verify", nargs=2, metavar=("EXECUTION", "DIGEST"),
                      help="Wait for a specific smoke test and verify its image")
    args = parser.parse_args()
    try:
        if args.verify:
            print(verify_execution(args.subscription, *args.verify))
        else:
            print(prepare(args.subscription, args.apply))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n" if type(error) is ValueError else
                    "Azure CLI check failed. Verify login, subscription and permissions.\n")
