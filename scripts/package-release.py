"""Add deployment instructions and notices to a verified Seedvarin OCI release archive."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shlex
import shutil
import tarfile
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
IMAGE_FILES = {
    "backend": "backend-linux-amd64.oci.tar",
    "gateway": "gateway-linux-amd64.oci.tar",
}
INPUT_FILES = {"LICENSE", "images.json", "SHA256SUMS", *IMAGE_FILES.values()}
SUPPLEMENTAL_FILES = {
    "README.md": ROOT / "docs/RELEASE.md",
    "THIRD_PARTY_NOTICES.md": ROOT / "docs/RELEASE-THIRD-PARTY-NOTICES.md",
    "compose.yaml": ROOT / "compose.yaml",
    "proxy/production.toml": ROOT / "proxy/production.toml",
    "licenses/openapi-fetch-0.15.2.txt": ROOT / "docs/licenses/openapi-fetch-0.15.2.txt",
    "licenses/hardened-container-base-images.txt": (
        ROOT / "docs/licenses/hardened-container-base-images.txt"
    ),
}


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(source: Path, staging: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    legacy_sidecars = {"._" + name for name in INPUT_FILES}
    with tarfile.open(source, "r:gz") as archive:
        for member in archive:
            if member.isfile() and member.name in legacy_sidecars:
                continue
            if not member.isfile() or member.name not in INPUT_FILES or member.name in files:
                raise ValueError(f"Unexpected member in source release: {member.name}")
            path = staging / member.name
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError(f"Missing file body: {member.name}")
            with stream, path.open("xb") as output:
                shutil.copyfileobj(stream, output)
            files[member.name] = path
    if set(files) != INPUT_FILES:
        raise ValueError("Source archive is missing a release file")
    expected = {name: checksum(path) for name, path in files.items() if name != "SHA256SUMS"}
    provided_lines = files["SHA256SUMS"].read_text(encoding="ascii").splitlines()
    provided = {name: digest for digest, name in (line.split() for line in provided_lines)}
    if provided != expected or len(provided_lines) != len(expected):
        raise ValueError("Source release checksums do not match")
    metadata = json.loads(files["images.json"].read_text(encoding="utf-8"))
    with (ROOT / "backend/pyproject.toml").open("rb") as pyproject:
        version = tomllib.load(pyproject)["project"]["version"]
    if (metadata["product"], metadata["version"], metadata["platform"]) != (
        "Seedvarin",
        version,
        "linux/amd64",
    ):
        raise ValueError(f"Expected a Seedvarin {version} Linux amd64 release")
    for role, name in IMAGE_FILES.items():
        image = metadata["images"][role]
        if image["file"] != name or image["sha256"] != expected[name]:
            raise ValueError(f"Source release image manifest does not match: {role}")
    return files


def write_release(output: Path, files: dict[str, Path]) -> None:
    ordered = sorted(files.items())
    file = output.open("xb")
    try:
        with file, gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for name, path in ordered:
                    member = tarfile.TarInfo(name)
                    member.size = path.stat().st_size
                    member.mode = 0o644
                    member.uname = member.gname = "root"
                    with path.open("rb") as contents:
                        archive.addfile(member, contents)
    except Exception:
        output.unlink(missing_ok=True)
        raise


def package(source: Path, output: Path) -> None:
    with TemporaryDirectory(dir=output.parent) as temporary:
        files = unpack(source, Path(temporary))
        checksums = files.pop("SHA256SUMS")
        files.update(SUPPLEMENTAL_FILES)
        guide = Path(temporary) / "README.md"
        guide.write_text(
            files["README.md"]
            .read_text(encoding="utf-8")
            .replace("archive=seedvarin-release.tar.gz", "archive=" + shlex.quote(output.name)),
            encoding="utf-8",
        )
        files["README.md"] = guide
        checksums.write_text(
            "".join(f"{checksum(path)}  {name}\n" for name, path in sorted(files.items())),
            encoding="ascii",
        )
        files["SHA256SUMS"] = checksums
        write_release(output, files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="existing OCI release archive")
    parser.add_argument("output", type=Path, help="new archive; never overwrites")
    args = parser.parse_args()
    package(args.source, args.output)


if __name__ == "__main__":
    main()
