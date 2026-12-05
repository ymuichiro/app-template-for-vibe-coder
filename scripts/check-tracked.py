"""Reject tracked local credentials/state; output paths only, not file contents."""

import subprocess
from pathlib import PurePosixPath

FORBIDDEN_NAMES: frozenset[str] = frozenset(
    {
        ".DS_Store",
        ".env",
        ".envrc",
        ".git-credentials",
        ".local",
        ".netrc",
        ".pypirc",
        "id_dsa",
        "id_ecdsa",
        "id_ecdsa_sk",
        "id_ed25519",
        "id_ed25519_sk",
        "id_rsa",
    }
)
FORBIDDEN_SUFFIXES: tuple[str, ...] = (".jks", ".key", ".keystore", ".p12", ".pem", ".pfx")


def main() -> None:
    # Run Git from the user's toolchain with fixed arguments and no shell.
    paths: list[str] = (
        subprocess.check_output(["/usr/bin/env", "git", "ls-files", "-z"])
        .decode(errors="surrogateescape")
        .split("\0")
    )
    forbidden: list[str] = []
    for path in paths:
        if any(
            part in FORBIDDEN_NAMES or part.startswith(".env.") or part.endswith(FORBIDDEN_SUFFIXES)
            for part in PurePosixPath(path).parts
        ):
            forbidden.append(path)
    if forbidden:
        for path in forbidden:
            print(f"Forbidden tracked file: {path!r}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
