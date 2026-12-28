"""Prepare an empty MedIntel staging group from Azure Cloud Shell (Bash)."""

import argparse
import json
import re
import shutil
import subprocess
from uuid import UUID

GROUP = "rg-medintel-staging"
REGION = "northeurope"


def azure(*args):
    cli = shutil.which("az")
    if not cli:
        raise ValueError("Run in Azure Cloud Shell (Bash) with the Azure CLI.")
    result = subprocess.run(  # noqa: S603 - fixed arguments and a validated subscription UUID
        [cli, *args, "--only-show-errors", "--output", "json"],
        check=True, capture_output=True, text=True, timeout=90,
    )
    return json.loads(result.stdout)


def prepare(subscription, apply=False):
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subscription", help="Azure for Students subscription UUID")
    parser.add_argument("--apply", action="store_true", help="Create the group if absent")
    args = parser.parse_args()
    try:
        print(prepare(args.subscription, args.apply))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n" if type(error) is ValueError else
                    "Azure CLI check failed. Verify login, subscription and permissions.\n")
