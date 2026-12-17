from pathlib import Path


def test_progress_document_is_bundled():
    """Source bundles intentionally omit local backups and database snapshots."""
    root = Path(__file__).resolve().parents[1]
    assert (root / "PROGRESS.md").exists()
