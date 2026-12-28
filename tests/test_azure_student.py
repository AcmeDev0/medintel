from unittest.mock import Mock

import pytest

from scripts import azure_student as stage

SID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def account():
    return {"subscriptionId": SID, "state": "Enabled",
            "subscriptionPolicies": {"quotaId": "AzureForStudents_2018-01-01",
                                     "spendingLimit": "On"}}


@pytest.mark.parametrize("change", [
    {"state": "Disabled"}, {"subscriptionId": "other"}, {"subscriptionPolicies": {}},
    {"subscriptionPolicies": {"quotaId": "PayAsYouGo", "spendingLimit": "On"}},
    {"subscriptionPolicies": {"quotaId": "AzureForStudents", "spendingLimit": "Off"}},
])
def test_reject_unverified_subscription(monkeypatch, account, change):
    cli = Mock(return_value=account | change)
    monkeypatch.setattr(stage, "azure", cli)
    with pytest.raises(ValueError):
        stage.prepare(SID, True)
    assert cli.call_count == 1


@pytest.mark.parametrize("exists,apply", [(False, False), (False, True), (True, True)])
def test_scope(monkeypatch, account, exists, apply):
    group = {"location": stage.REGION, "tags": {"project": "medintel", "environment": "staging"}}
    cli = Mock(side_effect=[account, exists, group])
    monkeypatch.setattr(stage, "azure", cli)
    stage.prepare(SID, apply)
    calls = [call.args for call in cli.call_args_list]
    assert [args[:2] for args in calls] == [
        ("rest", "--method"), ("group", "exists"),
    ] + ([("group", "show" if exists else "create")] if apply else [])
    assert all(SID in args and stage.GROUP in args for args in calls[1:])


RUN = "medintel-smoke-abc123"
DIGEST = "a" * 64


@pytest.mark.parametrize("case", ["pass", "wrong-run", "wrong-image", "wrong-command", "failed", "timeout"])
def test_exact_execution(monkeypatch, account, case):
    container = {"image": f"ghcr.io/acmedev0/medintel@sha256:{DIGEST}",
                 "command": ["python", "-m", "scripts.staging_smoke"]}
    if case == "wrong-image":
        container["image"] = "other:latest"
    if case == "wrong-command":
        container["command"] = ["true"]
    final = {"name": "other" if case == "wrong-run" else RUN,
             "properties": {"status": "Failed" if case == "failed" else "Succeeded",
                            "template": {"containers": [container]}}}
    cli = Mock(side_effect=[account, {"name": RUN, "properties": {"status": "Running"}}, final])
    monkeypatch.setattr(stage, "azure", cli)
    clock = Mock()
    clock.monotonic.side_effect = [0, 1, 301 if case == "timeout" else 6]
    monkeypatch.setattr(stage, "time", clock)
    if case == "pass":
        assert DIGEST in stage.verify_execution(SID, RUN, DIGEST)
    else:
        with pytest.raises(ValueError):
            stage.verify_execution(SID, RUN, DIGEST)
    for call in cli.call_args_list[1:]:
        assert call.args[:4] == ("containerapp", "job", "execution", "show")
        assert RUN in call.args and SID in call.args and stage.GROUP in call.args
