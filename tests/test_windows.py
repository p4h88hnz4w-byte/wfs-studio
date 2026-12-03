import json
import platform
import shutil
import subprocess
import sys
import zipfile

import pytest

from wfs_studio.copy_job import game_folder_name
from wfs_studio.extract import catalog_binary, format_command
from wfs_studio.saves import archive_format, write_save_archive


def test_windows_catalog_is_discovered_in_build_directory(tmp_path, monkeypatch):
    monkeypatch.delenv("WFS_CATALOG", raising=False)
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    built = tmp_path / "native" / "wfs-catalog" / "build" / "wfs-catalog.exe"
    built.parent.mkdir(parents=True)
    built.touch(mode=0o755)
    assert catalog_binary(tmp_path) == built


def test_windows_default_archive_is_a_zip_without_external_tools(tmp_path, monkeypatch):
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    monkeypatch.setattr(shutil, "which", lambda *_: None)
    root = tmp_path / "Backups"
    title = root / "usr" / "title" / "00050000" / "10112200"
    (title / "empty").mkdir(parents=True)
    (title / "save.dat").write_bytes(b"data")
    assert archive_format() == "zip"
    archive = write_save_archive(root, ["usr/title/00050000/10112200"], tmp_path / "My Backup")
    assert archive == tmp_path / "My Backup.zip"
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.read("usr/title/00050000/10112200/save.dat") == b"data"
        assert bundle.getinfo("usr/title/00050000/10112200/empty/").is_dir()


@pytest.mark.skipif(sys.platform != "win32", reason="Exercises Windows filesystem names")
@pytest.mark.parametrize("title", ['Game? "Special" <Edition> * |', "CON.Special"])
def test_game_copy_folder_can_be_created_on_windows(tmp_path, title):
    name = game_folder_name(title, "00050000-10112200")
    (tmp_path / name).mkdir()
    assert not name.startswith("CON.")
    assert name.endswith(" [00050000-10112200]")


@pytest.mark.skipif(sys.platform != "win32", reason="Exercises Windows PowerShell")
def test_windows_command_preview_round_trips_in_powershell(tmp_path):
    script = tmp_path / "Print arguments.py"
    script.write_text("import json, sys; print(json.dumps(sys.argv[1:]))", encoding="utf-8")
    args = [r"C:\Wii U\Ben's dump.img", "C:\\Backups & Extras\\", "/usr/title"]
    command = format_command([sys.executable, str(script), *args])
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        check=True, capture_output=True, text=True,
    )
    assert json.loads(result.stdout) == args
