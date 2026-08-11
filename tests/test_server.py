"""Integration tests for FastAPI server endpoints."""

import unittest
from fastapi.testclient import TestClient
from server import app


class TestServerEndpoints(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_serve_index_html(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Electoral Roll Converter", response.text)
        self.assertIn("voters.xlsx", response.text)

    def test_invalid_upload_format(self):
        response = self.client.post(
            "/api/convert",
            files={"file": ("test.txt", b"dummy content", "text/plain")}
        )
        self.assertEqual(response.status_code, 400)

    def test_get_invalid_status_job(self):
        response = self.client.get("/api/status/non_existent_job_123")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
