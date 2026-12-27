"""Unit tests for backend.hash_verifier."""

from __future__ import annotations

import unittest

from backend.hash_verifier import MultiHasher, compare_hashes


class TestHashVerifier(unittest.TestCase):
    def test_hash_match(self) -> None:
        h1 = MultiHasher(use_md5=True, use_sha1=True, use_sha256=True)
        h1.update(b"forensic-test-data")
        r1 = h1.finalize()

        h2 = MultiHasher(use_md5=True, use_sha1=True, use_sha256=True)
        h2.update(b"forensic-test-data")
        r2 = h2.finalize()

        ver = compare_hashes(r1, r2)
        self.assertTrue(ver.verified)
        self.assertEqual(ver.mismatched_algorithms, [])

    def test_hash_mismatch_detected(self) -> None:
        h1 = MultiHasher(use_sha256=True)
        h1.update(b"original-data")
        h2 = MultiHasher(use_sha256=True)
        h2.update(b"tampered-data")

        ver = compare_hashes(h1.finalize(), h2.finalize())
        self.assertFalse(ver.verified)
        self.assertIn("SHA-256", ver.mismatched_algorithms)


if __name__ == "__main__":
    unittest.main()
