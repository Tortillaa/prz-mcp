import hashlib
import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "download_bicing", Path(__file__).resolve().parents[1] / "examples" / "download_bicing.py"
)
download_bicing = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(download_bicing)


def test_hash_mismatch_exits_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(download_bicing, "fetch", lambda url: b"not the real csv")
    with pytest.raises(SystemExit) as exc:
        download_bicing.main(tmp_path)
    assert exc.value.code not in (None, 0)
    assert list(tmp_path.iterdir()) == []


def test_matching_hash_writes_bytes_and_skips_second_download(tmp_path, monkeypatch, capsys):
    data = b"a,b\n1,2\n"
    calls = []
    monkeypatch.setattr(download_bicing, "SHA256", hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(download_bicing, "fetch", lambda url: calls.append(url) or data)

    download_bicing.main(tmp_path)
    download_bicing.main(tmp_path)

    assert (tmp_path / download_bicing.FILENAME).read_bytes() == data
    assert len(calls) == 1
    out = capsys.readouterr().out
    assert "Open Data BCN" in out and "CC BY 4.0" in out
