"""Download source files into data/sources/<slug>/raw/ and record them in source.yaml."""
from __future__ import annotations

import hashlib
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

from ..io import read_yaml, write_yaml

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
MAGIC = {"pdf": b"%PDF", "zip": b"PK\x03\x04"}


class FetchError(Exception):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def filename_for(url: str) -> str:
    name = unquote(Path(urlsplit(url).path).name) or "download"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def download(url: str, dest: Path, expect: str | None = "pdf", timeout: int = 60) -> Path:
    """Fetch ``url`` into ``dest``. With ``expect`` the first bytes must match that file type; an HTML page in its
    place usually means a login, captcha or error page, which is reported instead of saved."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
    except Exception as e:  # urllib raises several unrelated types
        raise FetchError(f"{url}: {e}") from e
    if expect and not body.startswith(MAGIC[expect]):
        head = body[:300].decode("utf-8", "replace").lower()
        kind = "an HTML page" if "<html" in head or "<!doctype" in head else "something else"
        raise FetchError(f"{url}: expected {expect}, got {kind} ({len(body)} bytes)")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(body)
    return dest


def record(source_dir: Path, path: Path, url: str | None, role: str | None = None) -> dict:
    """Add or update the file's entry (sha256, url, time) in source.yaml."""
    meta_path = source_dir / "source.yaml"
    meta = read_yaml(meta_path) or {}
    rel = str(path.relative_to(source_dir))
    files = meta.setdefault("files", [])
    entry = next((f for f in files if f["path"] == rel), None)
    if entry is None:
        entry = {"path": rel}
        files.append(entry)
    entry.update({
        "url": url,
        "sha256": sha256(path),
        "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    })
    if role:
        entry["role"] = role
    if url and url not in meta.setdefault("urls", []):
        meta["urls"].append(url)
    write_yaml(meta_path, meta)
    return entry


def fetch(source_dir: Path, url: str, name: str | None = None, role: str | None = None,
          expect: str | None = "pdf") -> dict:
    dest = source_dir / "raw" / (name or filename_for(url))
    download(url, dest, expect=expect)
    return record(source_dir, dest, url, role)
