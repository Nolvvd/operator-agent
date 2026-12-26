"""The pages in evidence/ are exactly what scripts/evidence.py makes from the raw files, so nobody can edit a figure by hand."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_evidence_pages_come_from_the_raw_files(tmp_path):
    spec = importlib.util.spec_from_file_location("evidence", ROOT / "scripts" / "evidence.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    script.OUT = tmp_path
    script.main()
    made = {page.name: page.read_text(encoding="utf-8") for page in tmp_path.glob("*.md")}
    assert len(made) == 6
    assert made == {page.name: page.read_text(encoding="utf-8") for page in (ROOT / "evidence").glob("*.md")}
