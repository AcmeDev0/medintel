import hashlib

import httpx
import pytest

from scripts.watch_guidance import fingerprint


def test_pdf_monitor_preserves_version():
    body = b"%PDF-1.7 test"
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body))) as c:
        assert fingerprint("https://son.gov.ng/example.pdf", c) == hashlib.sha256(body).hexdigest()
        with pytest.raises(ValueError):
            fingerprint("https://son.gov.ng.invalid/example.pdf", c)


@pytest.mark.parametrize("response", [
    httpx.Response(302, headers={"location": "https://example.org/other.pdf"}),
    httpx.Response(200, text="Unavailable"),
])
def test_reject_wrong_authority_or_html(response):
    with httpx.Client(transport=httpx.MockTransport(lambda _: response)) as c:
        with pytest.raises(ValueError):
            fingerprint("https://www.nafdac.gov.ng/test.pdf", c)
