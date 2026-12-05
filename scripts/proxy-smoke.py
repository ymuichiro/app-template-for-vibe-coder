"""Run against an actual nonpublic staging gateway; no JWT/credentials printed."""
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request


def main() -> None:
    origin = os.environ.get("PROXY_SMOKE_ORIGIN", "https://localhost:9443").rstrip("/")
    parsed = urllib.parse.urlsplit(origin)
    if parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.query or parsed.fragment:
        raise SystemExit("Set an HTTPS origin without a path")
    context = ssl.create_default_context(cafile=os.environ.get("PROXY_SMOKE_CA_FILE"))
    cases = [
        ("GET", "/api/me", 401),
        ("POST", "/internal/storage/authorize", None),
        ("GET", "/api/%2e%2e/%2e%2e/etc/passwd", None),
        ("GET", "/static/%2e%2e/%2e%2e/etc/passwd", None),
    ]
    for method, path, expected in cases:
        request = urllib.request.Request(origin + path, method=method, headers={"X-Authenticated-User": "p1_" + "a" * 64})
        try:
            with urllib.request.urlopen(request, timeout=10, context=context) as response:
                status = response.status
        except urllib.error.HTTPError as error:
            status = error.code
        # A protected/invalid path may respond with any safe 4xx, but never 2xx.
        if (expected is not None and status != expected) or (expected is None and status not in {400, 401, 403, 404}):
            raise SystemExit(f"Unexpected status {status} for {path}")
        print(f"{path}: {status}")


if __name__ == "__main__":
    main()
