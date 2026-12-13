"""B: the guard in tests/__init__.py stops any test from reaching the internet.

This file also makes sure the guard is switched on in a full run
(python -m unittest discover -s tests loads every test file before running any test)."""

import unittest

import requests

import tests  # noqa: F401  (switches the guard on)


class NoOutsideServicesTest(unittest.TestCase):
    def test_a_real_request_fails_loudly(self):
        with self.assertRaises(RuntimeError) as caught:
            requests.get("https://api.open-meteo.com/v1/forecast", timeout=1)
        self.assertIn("never call real outside services", str(caught.exception))

    def test_a_patched_call_still_works(self):
        from unittest.mock import patch
        with patch("weather.requests.get") as fake:
            fake.return_value.json.return_value = {"ok": True}
            import weather
            self.assertEqual(weather.requests.get("x").json(), {"ok": True})


if __name__ == "__main__":
    unittest.main()
