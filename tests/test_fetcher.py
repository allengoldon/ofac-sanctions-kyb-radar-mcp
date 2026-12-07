"""Unit tests for SSRF-hardened HTTPS fetcher and retry behavior."""

from __future__ import annotations

import io
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, List

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.fetcher import (
    FetchError,
    SafeHttpFetcher,
    SSRFBlockedError,
    validate_public_https_url,
)


class _DummyResponse:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._buf = io.BytesIO(payload)
        self.status = status

    def read(self, amt: int = -1) -> bytes:
        return self._buf.read(amt)

    def __enter__(self) -> "_DummyResponse":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


class _MockOpener(urllib.request.OpenerDirector):
    def __init__(self, outcomes: List[Any]) -> None:
        super().__init__()
        self._outcomes = list(outcomes)
        self.calls = 0

    def open(self, fullurl: Any, data: Any = None, timeout: Any = None) -> Any:
        self.calls += 1
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class TestSafeHttpFetcher(unittest.TestCase):
    def test_blocks_http_non_allowlisted_and_ip_literals(self) -> None:
        public_dns = lambda host, port: ["23.45.67.89"]

        # Non-HTTPS rejected
        with self.assertRaises(SSRFBlockedError):
            validate_public_https_url(
                "http://www.treasury.gov/ofac/downloads/sdn.csv",
                dns_resolver=public_dns,
            )

        # Non-allowlisted domain rejected
        with self.assertRaises(SSRFBlockedError):
            validate_public_https_url(
                "https://evil.example.com/sdn.csv",
                dns_resolver=public_dns,
            )

        # Arbitrary S3 bucket rejected
        with self.assertRaises(SSRFBlockedError):
            validate_public_https_url(
                "https://evil-bucket.s3.amazonaws.com/sdn.csv",
                dns_resolver=public_dns,
            )

        # Direct IP literal rejected
        with self.assertRaises(SSRFBlockedError):
            validate_public_https_url(
                "https://169.254.169.254/latest/meta-data/",
                dns_resolver=public_dns,
            )

        # Non-443 port rejected
        with self.assertRaises(SSRFBlockedError):
            validate_public_https_url(
                "https://data.trade.gov:8443/downloadable_consolidated_screening_list/v1/consolidated.csv",
                dns_resolver=public_dns,
            )

        # Embedded credentials rejected
        with self.assertRaises(SSRFBlockedError):
            validate_public_https_url(
                "https://user:pass@www.treasury.gov/ofac/downloads/sdn.csv",
                dns_resolver=public_dns,
            )

    def test_blocks_private_loopback_metadata_and_cgnat_dns_resolutions(self) -> None:
        blocked_ips = [
            "127.0.0.1",
            "10.0.0.5",
            "172.16.10.1",
            "192.168.1.1",
            "169.254.169.254",
            "100.64.0.1",
            "::1",
            "fe80::1",
            "::ffff:127.0.0.1",
        ]
        for ip in blocked_ips:
            with self.subTest(ip=ip):
                with self.assertRaises(SSRFBlockedError):
                    validate_public_https_url(
                        "https://www.treasury.gov/ofac/downloads/sdn.csv",
                        dns_resolver=lambda host, port, _ip=ip: [_ip],
                    )

    def test_allows_official_public_endpoints(self) -> None:
        public_dns = lambda host, port: ["151.101.0.144"]
        urls = [
            "https://www.treasury.gov/ofac/downloads/sdn.csv",
            "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONS_PRIM.CSV",
            "https://wc2h-sls-prod-public-published.s3.us-gov-west-1.amazonaws.com/Published/SDN.CSV",
            "https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(
                    validate_public_https_url(url, dns_resolver=public_dns),
                    url,
                )

    def test_retries_transient_503_and_decodes_csv_text(self) -> None:
        err_503 = urllib.error.HTTPError(
            url="https://www.treasury.gov/ofac/downloads/sdn.csv",
            code=503,
            msg="Service Unavailable",
            hdrs={},
            fp=None,
        )
        ok_body = b'\xef\xbb\xbf36,"AEROCARIBBEAN AIRLINES",-0- ,"CUBA"\r\n'
        opener = _MockOpener([err_503, _DummyResponse(ok_body)])
        slept: List[float] = []

        fetcher = SafeHttpFetcher(
            max_retries=2,
            backoff_seconds=0.1,
            dns_resolver=lambda host, port: ["52.22.10.5"],
            sleep_fn=slept.append,
            opener_factory=lambda: opener,
        )
        text = fetcher.get_text("https://www.treasury.gov/ofac/downloads/sdn.csv")
        self.assertTrue(text.startswith('36,"AEROCARIBBEAN AIRLINES"'))
        self.assertEqual(opener.calls, 2)
        self.assertEqual(len(slept), 1)

    def test_does_not_retry_404_and_enforces_size_limit(self) -> None:
        err_404 = urllib.error.HTTPError(
            url="https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv",
            code=404,
            msg="Not Found",
            hdrs={},
            fp=None,
        )
        opener_404 = _MockOpener([err_404])
        fetcher = SafeHttpFetcher(
            max_retries=2,
            dns_resolver=lambda host, port: ["52.22.10.5"],
            sleep_fn=lambda _: None,
            opener_factory=lambda: opener_404,
        )
        with self.assertRaises(FetchError):
            fetcher.get_text(
                "https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv"
            )
        self.assertEqual(opener_404.calls, 1)

        huge = b"a" * 5000
        opener_big = _MockOpener([_DummyResponse(huge)])
        capped_fetcher = SafeHttpFetcher(
            max_retries=0,
            max_response_bytes=1024,
            dns_resolver=lambda host, port: ["52.22.10.5"],
            opener_factory=lambda: opener_big,
        )
        with self.assertRaises(FetchError):
            capped_fetcher.get_text("https://www.treasury.gov/ofac/downloads/sdn.csv")


if __name__ == "__main__":
    unittest.main()
