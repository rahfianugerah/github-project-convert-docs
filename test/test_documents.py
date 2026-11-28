"""Project files: LICENSE, CODE_OF_CONDUCT.md, CLAUDE.md, and AGENTS.md (F-008, F-009)."""

import re

from app.settings import ROOT

MIT = """MIT License

Copyright (c) 2026 Rahfi

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def test_nfr_doc_02_wave1_root_files_exist():
    # SECURITY.md and CONTRIBUTING.md arrive in wave 3 and are checked at the release.
    assert (ROOT / "LICENSE").is_file() and (ROOT / "CODE_OF_CONDUCT.md").is_file()


def test_nfr_doc_04_claude_and_agents_are_byte_identical():
    assert (ROOT / "CLAUDE.md").read_bytes() == (ROOT / "AGENTS.md").read_bytes()


def test_f009_license_is_the_full_mit_text():
    assert (ROOT / "LICENSE").read_text(encoding="utf-8") == MIT


def test_f008_code_of_conduct_contact_is_the_profile_with_no_email():
    text = (ROOT / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
    assert "GitHub profile" in text
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    assert "[contact email]" not in text and "[Project Name]" not in text
