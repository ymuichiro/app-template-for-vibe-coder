import hashlib
import io
import json
import runpy
import tarfile
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/package-release.py"
package: Callable[[Path, Path], None] = runpy.run_path(str(SCRIPT))["package"]


def source_archive(path: Path, *, corrupt_hash: bool = False) -> dict[str, bytes]:
    images = {"backend": b"backend fixture", "gateway": b"gateway fixture"}
    files = {f"{role}-linux-amd64.oci.tar": data for role, data in images.items()}
    with (ROOT / "backend/pyproject.toml").open("rb") as config:
        version = tomllib.load(config)["project"]["version"]
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    files["images.json"] = json.dumps(
        {
            "product": "Seedvarin",
            "version": version,
            "platform": "linux/amd64",
            "images": {
                role: {
                    "file": f"{role}-linux-amd64.oci.tar",
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
                for role, data in images.items()
            },
        }
    ).encode()
    rows = [f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files.items()]
    if corrupt_hash:
        rows[0] = "0" * 64 + rows[0][64:]
    files["SHA256SUMS"] = "".join(rows).encode()
    with tarfile.open(path, "w:gz") as archive:
        for name, data in {**files, "._LICENSE": b"fixture metadata"}.items():
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return files


def test_adds_matching_guide_and_notices_with_neutral_headers(tmp_path: Path) -> None:
    original = tmp_path / "original.tar.gz"
    baseline = source_archive(original)
    release = tmp_path / "seedvarin-guide-candidate.tar.gz"
    package(original, release)
    with tarfile.open(release) as archive:
        contents: dict[str, bytes] = {}
        for member in archive:
            assert member.isfile()
            assert member.uid == member.gid == 0
            stream = archive.extractfile(member)
            assert stream is not None
            with stream:
                contents[member.name] = stream.read()
    assert "._LICENSE" not in contents
    assert f"archive={release.name}\n".encode() in contents["README.md"]
    assert contents["compose.yaml"] == (ROOT / "compose.yaml").read_bytes()
    assert contents["proxy/production.toml"] == (ROOT / "proxy/production.toml").read_bytes()
    for name in (
        "THIRD_PARTY_NOTICES.md",
        "licenses/hardened-container-base-images.txt",
        "licenses/openapi-fetch-0.15.2.txt",
    ):
        assert contents[name]
    for name, data in baseline.items():
        if name != "SHA256SUMS":
            assert contents[name] == data
    checksums = {
        name: digest
        for digest, name in (
            row.split() for row in contents.pop("SHA256SUMS").decode().splitlines()
        )
    }
    assert checksums == {name: hashlib.sha256(data).hexdigest() for name, data in contents.items()}


def test_rejects_wrong_input_hash_and_preserves_existing_output(tmp_path: Path) -> None:
    original = tmp_path / "original.tar.gz"
    output = tmp_path / "output.tar.gz"
    source_archive(original, corrupt_hash=True)
    with pytest.raises(ValueError, match="checksums do not match"):
        package(original, output)
    assert not output.exists()
    source_archive(original)
    output.write_bytes(b"existing output")
    with pytest.raises(FileExistsError):
        package(original, output)
    assert output.read_bytes() == b"existing output"
