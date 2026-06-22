"""Tests for mpx_auth."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from literature_mcp import mpx_auth


class TestParseDotenv(unittest.TestCase):
    def test_basic(self):
        env = mpx_auth.parse_dotenv(
            "# comment\nFOO=bar\nMATHPIX_SNIP_EMAIL=test@example.com\n"
        )
        self.assertEqual(env["FOO"], "bar")
        self.assertEqual(env["MATHPIX_SNIP_EMAIL"], "test@example.com")

    def test_quoted_and_escaped(self):
        env = mpx_auth.parse_dotenv('TOKEN=line1\\nline2\nNAME="hello"')
        self.assertEqual(env["TOKEN"], "line1\nline2")
        self.assertEqual(env["NAME"], "hello")


class TestHasMpxAuth(unittest.TestCase):
    def test_token(self):
        self.assertTrue(mpx_auth.has_mpx_auth({"MATHPIX_SNIP_AUTH_TOKEN": "abc"}))

    def test_api_key(self):
        self.assertTrue(mpx_auth.has_mpx_auth({"MATHPIX_OCR_API_KEY": "key"}))

    def test_missing(self):
        self.assertFalse(mpx_auth.has_mpx_auth({}))


class TestCheckMpxAuthStatus(unittest.TestCase):
    @patch("literature_mcp.mpx_auth.MPX_CONFIG_FILE")
    def test_not_configured(self, mock_config_file):
        mock_config_file.is_file.return_value = False
        with patch("literature_mcp.mpx_auth.load_dotenv_file", return_value={}):
            status = mpx_auth.check_mpx_auth_status()
        self.assertFalse(status["configured"])
        self.assertIn("One-time setup", status["mpx_cli_hint"])


class TestSyncTokenFromRenviron(unittest.TestCase):
    @patch("literature_mcp.mpx_auth.load_mpx_env", return_value={})
    def test_missing_credentials(self, _mock_env):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = mpx_auth.sync_token_from_renviron(root)
            self.assertFalse(result["success"])
            self.assertIn("MATHPIX_SNIP_EMAIL", result["error"])

    @patch("literature_mcp.mpx_auth.snip_login", return_value="token123")
    @patch("literature_mcp.mpx_auth._write_mpx_config")
    def test_success(self, mock_write, mock_login):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".Renviron").write_text(
                "MATHPIX_SNIP_EMAIL=a@b.com\nMATHPIX_SNIP_PASSWORD=secret\n",
                encoding="utf-8",
            )
            result = mpx_auth.sync_token_from_renviron(root)
            self.assertTrue(result["success"])
            mock_login.assert_called_once_with("a@b.com", "secret")
            mock_write.assert_called_once()
