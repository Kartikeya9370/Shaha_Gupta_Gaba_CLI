import importlib
from pathlib import Path

import config


def test_default_contacts_file_is_in_project_root(monkeypatch):
    monkeypatch.delenv("CONTACTS_FILE", raising=False)
    reloaded = importlib.reload(config)
    project_root = Path(reloaded.__file__).resolve().parent
    assert reloaded.Config.BASE_DIR == str(project_root)
    assert reloaded.Config.CONTACTS_FILE == str(project_root / "contacts.json")


def test_contacts_file_can_be_overridden_by_environment(monkeypatch, tmp_path):
    custom = tmp_path / "custom.json"
    monkeypatch.setenv("CONTACTS_FILE", str(custom))
    reloaded = importlib.reload(config)
    assert reloaded.Config.CONTACTS_FILE == str(custom)
    monkeypatch.delenv("CONTACTS_FILE")
    importlib.reload(config)
