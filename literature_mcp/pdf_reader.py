"""PDF text extraction utilities."""

from __future__ import annotations

import os
from typing import Any

import PyPDF2


def read_pdf(
    file_path: str,
    password: str | None = None,
    pages: list[int] | None = None,
) -> dict[str, Any]:
    """Read a PDF file and extract text by page."""
    if not os.path.exists(file_path):
        return {
            "success": False,
            "error": f"File not found: {file_path}",
        }

    try:
        with open(file_path, "rb") as handle:
            pdf_reader = PyPDF2.PdfReader(handle)
            is_encrypted = pdf_reader.is_encrypted

            if is_encrypted:
                if password is None:
                    return {
                        "success": False,
                        "error": "This PDF is password-protected. Please provide a password.",
                        "is_encrypted": True,
                        "password_required": True,
                    }
                if not pdf_reader.decrypt(password):
                    return {
                        "success": False,
                        "error": "Incorrect password or PDF could not be decrypted",
                        "is_encrypted": True,
                        "password_required": True,
                    }

            metadata: dict[str, Any] = {}
            if pdf_reader.metadata:
                for key, value in pdf_reader.metadata.items():
                    clean_key = key[1:] if key.startswith("/") else key
                    metadata[clean_key] = value

            total_pages = len(pdf_reader.pages)
            pages_to_extract = pages or list(range(1, total_pages + 1))
            zero_indexed_pages = [
                page_number - 1
                for page_number in pages_to_extract
                if 1 <= page_number <= total_pages
            ]

            content: dict[int, str] = {}
            for page_number in zero_indexed_pages:
                page = pdf_reader.pages[page_number]
                content[page_number + 1] = page.extract_text() or ""

            return {
                "success": True,
                "is_encrypted": is_encrypted,
                "total_pages": total_pages,
                "extracted_pages": list(content.keys()),
                "metadata": metadata,
                "content": content,
            }
    except Exception as exc:
        return {
            "success": False,
            "error": f"Error processing PDF: {exc}",
        }
