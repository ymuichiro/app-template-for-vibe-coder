import re
import tomllib
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    with (root / "mise.toml").open("rb") as file:
        tools = tomllib.load(file)["tools"]
    dockerfile = (root / "Dockerfile").read_text()
    for name, tool in (
        ("PYTHON_MINOR", "python"),
        ("NODE_VERSION", "node"),
        ("UV_VERSION", "uv"),
        ("PNPM_VERSION", "pnpm"),
    ):
        match = re.search(rf"^ARG {name}=([^\n]+)$", dockerfile, flags=re.MULTILINE)
        if match is None or match.group(1) != tools[tool]:
            raise SystemExit(f"Dockerfile {name} does not match mise.toml {tool}")
    print("Dockerfile version defaults match mise.toml")


if __name__ == "__main__":
    main()
