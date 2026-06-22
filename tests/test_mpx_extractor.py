"""Tests for mpx_extractor."""

from __future__ import annotations

import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from literature_mcp import mpx_extractor


class TestRunMpxConvert(unittest.TestCase):
    @patch("literature_mcp.mpx_extractor.resolve_mpx_argv", return_value=None)
    def test_missing_mpx(self, _mock_argv):
        with tempfile.TemporaryDirectory() as tmp:
            result = mpx_extractor.run_mpx_convert(Path("a.pdf"), Path(tmp) / "b.mmd")
        self.assertFalse(result["success"])
        self.assertIn("not found", result["error"])

    @patch("literature_mcp.mpx_extractor.ensure_mpx_auth")
    @patch("literature_mcp.mpx_extractor.subprocess.run")
    @patch("literature_mcp.mpx_extractor.discover_mpx_command", return_value="mpx")
    def test_extract_mmd_success(self, _cmd, mock_run, mock_auth):
        mock_auth.return_value = {"MATHPIX_SNIP_AUTH_TOKEN": "t", "MATHPIX_SNIP_PRICING_AGREE": "true"}
        mock_run.return_value = unittest.mock.Mock(returncode=0, stdout="", stderr="")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "paper.pdf"
            dst = Path(tmp) / "paper.mmd"
            src.write_bytes(b"%PDF-1.4")
            dst.write_text("# mmd content", encoding="utf-8")
            result = mpx_extractor.extract_mmd(src, Path(tmp), "paper")
        self.assertTrue(result["success"])
        self.assertEqual(result["content_mmd"], "# mmd content")


class TestUnpackTexZip(unittest.TestCase):
    def test_unpack_flat_tex(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            tex_zip = work / "paper.tex.zip"
            tex_out = work / "paper.tex"
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                archive.writestr("nested/path/paper.tex", b"\\documentclass{article}")
            tex_zip.write_bytes(buffer.getvalue())

            result = mpx_extractor.unpack_tex_zip(tex_zip, tex_out)
            self.assertTrue(result["success"])
            self.assertTrue(tex_out.is_file())
            self.assertFalse(tex_zip.is_file())
            self.assertIn("\\documentclass", tex_out.read_text(encoding="utf-8"))

    def test_invalid_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            bad = work / "bad.tex.zip"
            bad.write_bytes(b"{}")
            result = mpx_extractor.unpack_tex_zip(bad, work / "out.tex")
        self.assertFalse(result["success"])


class TestConvertMmdToTex(unittest.TestCase):
    @patch("literature_mcp.mpx_extractor._convert_mmd_text_to_tex")
    def test_convert_pipeline(self, mock_convert):
        mock_convert.return_value = {
            "success": True,
            "tex": "\\documentclass{article}\n\\begin{document}\nhi\n\\end{document}\n",
            "tex_bytes": 50,
        }
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            mmd = work / "paper.mmd"
            mmd.write_text("# title", encoding="utf-8")
            result = mpx_extractor.convert_mmd_to_tex(mmd, work, "paper")
            self.assertTrue(result["success"])
            self.assertTrue(Path(result["content_tex_path"]).is_file())
            self.assertEqual(result["tex_conversion"], "mmd_export")


class TestRunMpxConvertCommands(unittest.TestCase):
    @patch("literature_mcp.mpx_extractor.ensure_mpx_auth", side_effect=RuntimeError("no auth"))
    def test_auth_failure(self, _mock_auth):
        with tempfile.TemporaryDirectory() as tmp:
            result = mpx_extractor.run_mpx_convert(
                Path(tmp) / "a.pdf",
                Path(tmp) / "a.mmd",
            )
        self.assertFalse(result["success"])
        self.assertIn("no auth", result["error"])
