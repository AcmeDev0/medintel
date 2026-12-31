from urllib.parse import urlencode

import pytest

from scripts.check_google_auth import check_redirect

BASE = "https://project.example.org"
CLIENT = "sample.apps.googleusercontent.com"
GOOGLE = "https://accounts.google.com/o/oauth2/v2/auth?"
PARAMS = {
    "redirect_uri": BASE + "/auth/v1/callback",
    "client_id": CLIENT,
    "response_type": "code",
    "state": "sample",
}


def test_check_google_redirect():
    check_redirect(GOOGLE + urlencode(PARAMS), BASE, CLIENT)


@pytest.mark.parametrize(
    "change",
    [
        {"redirect_uri": "https://other.example.org/auth/v1/callback"},
        {"client_id": "different"},
        {"response_type": "token"},
        {"state": ""},
        {"client_secret": "unexpected"},
    ],
)
def test_invalid_google_settings(change):
    with pytest.raises(ValueError):
        check_redirect(GOOGLE + urlencode(PARAMS | change), BASE, CLIENT)


def test_wrong_destination():
    with pytest.raises(ValueError):
        check_redirect(
            "https://accounts.google.com.example.org/?" + urlencode(PARAMS), BASE, CLIENT
        )
