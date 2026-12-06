"""Registry of every source ever proposed (data/sources/registry.json).

Entries are never deleted. Discarded and blocked entries keep their reason so scouts never propose them again.
A source is identified by a fingerprint (board|organization|year|role) when all four are known, otherwise by its
normalized URL; lookups match any of an entry's URLs or its fingerprint, so mirrors of one exam collapse into one entry.
"""
from __future__ import annotations

import fcntl
import re
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from . import paths
from .io import DataError, read_json, validate, write_json

STATUSES = ("candidate", "fetched", "extracted", "discarded", "blocked")
NEEDS_REASON = ("discarded", "blocked")
FIELDS = ("title", "kind", "board", "organization", "year", "role", "access", "has_answer_key")


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if parts.port and parts.port not in (80, 443):
        host = f"{host}:{parts.port}"
    path = re.sub(r"/+$", "", parts.path) or ""
    return urlunsplit(("", host, path, "", "")).lstrip("/")


def fingerprint(board, organization, year, role) -> str | None:
    if not all([board, organization, year, role]):
        return None
    return "|".join(slugify(x) for x in (board, organization, year, role))


def make_key(urls: list[str], fp: str | None) -> str:
    if fp:
        return f"fp:{fp}"
    if not urls:
        raise DataError("a source needs at least one URL or a full board/organization/year/role")
    return f"url:{normalize_url(urls[0])}"


class Registry:
    def __init__(self, data: dict, path: Path):
        self.data = data
        self.path = path

    @classmethod
    def load(cls, path: Path | None = None) -> "Registry":
        path = path or paths.registry_path()
        data = read_json(path) if path.exists() else {"sources": []}
        validate(data, "registry", str(path))
        return cls(data, path)

    @classmethod
    @contextmanager
    def editing(cls, path: Path | None = None):
        """Load, yield and save the registry under an exclusive lock, so parallel agents don't lose updates."""
        path = path or paths.registry_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            reg = cls.load(path)
            yield reg
            reg.save()

    def save(self) -> None:
        validate(self.data, "registry", str(self.path))
        write_json(self.path, self.data)

    @property
    def entries(self) -> list[dict]:
        return self.data["sources"]

    def get(self, key: str) -> dict | None:
        return next((e for e in self.entries if e["key"] == key), None)

    def find(self, urls: list[str] = (), fp: str | None = None) -> dict | None:
        """Existing entry matching any of the URLs or the fingerprint."""
        wanted = {normalize_url(u) for u in urls if u}
        for e in self.entries:
            if fp and e.get("fingerprint") == fp:
                return e
            if wanted & {normalize_url(u) for u in e["urls"]}:
                return e
        return None

    def lookup(self, query: str) -> dict | None:
        """Find by key, URL or fingerprint string (as typed on the command line)."""
        if query.startswith(("fp:", "url:")):
            return self.get(query)
        if "://" in query or "/" in query:
            return self.find([query])
        return self.find(fp=query)

    def add(self, urls: list[str], status: str = "candidate", reason: str | None = None,
            seen_by: str | None = None, nodes: list[str] = (), **fields) -> tuple[dict, bool]:
        """Add a source or, if it is already known, merge the new URLs/sighting into it.

        Returns (entry, created). An existing entry keeps its status: a known discarded source is never revived.
        """
        if status not in STATUSES:
            raise DataError(f"unknown status {status!r}")
        if status in NEEDS_REASON and not (reason or "").strip():
            raise DataError(f"status {status!r} needs a reason")
        fp = fingerprint(fields.get("board"), fields.get("organization"), fields.get("year"), fields.get("role"))
        entry = self.find(urls, fp)
        stamp = now()
        if entry:
            known = {normalize_url(u) for u in entry["urls"]}
            entry["urls"] += [u for u in urls if normalize_url(u) not in known]
            if seen_by and seen_by not in entry.setdefault("seen_by", []):
                entry["seen_by"].append(seen_by)
            for k in FIELDS:
                if entry.get(k) is None and fields.get(k) is not None:
                    entry[k] = fields[k]
            entry["nodes"] = sorted(set(entry.get("nodes", [])) | set(nodes))
            entry["updated_at"] = stamp
            return entry, False
        entry = {
            "key": make_key(urls, fp),
            "status": status,
            "reason": reason,
            "urls": list(urls),
            "fingerprint": fp,
            "slug": fields.pop("slug", None),
            **{k: fields.get(k) for k in FIELDS},
            "nodes": sorted(set(nodes)),
            "first_seen": stamp,
            "updated_at": stamp,
            "seen_by": [seen_by] if seen_by else [],
            "history": [{"at": stamp, "status": status, "reason": reason, "by": seen_by}],
        }
        self.entries.append(entry)
        return entry, True

    def set_status(self, key: str, status: str, reason: str | None = None, slug: str | None = None,
                   by: str | None = None) -> dict:
        entry = self.lookup(key)
        if entry is None:
            raise DataError(f"no registry entry for {key!r}")
        if status not in STATUSES:
            raise DataError(f"unknown status {status!r}")
        if status in NEEDS_REASON and not (reason or "").strip():
            raise DataError(f"status {status!r} needs a reason")
        stamp = now()
        entry["status"] = status
        entry["reason"] = reason
        if slug:
            entry["slug"] = slug
        entry["updated_at"] = stamp
        entry.setdefault("history", []).append({"at": stamp, "status": status, "reason": reason, "by": by})
        return entry

    def discard(self, key: str, reason: str, blocked: bool = False, by: str | None = None) -> dict:
        return self.set_status(key, "blocked" if blocked else "discarded", reason=reason, by=by)

    def list(self, status: str | None = None) -> list[dict]:
        return [e for e in self.entries if status is None or e["status"] == status]

    def snapshot(self) -> dict:
        """Compact view handed to scouts so they can skip known sources."""
        return {
            "fingerprints": sorted(e["fingerprint"] for e in self.entries if e.get("fingerprint")),
            "urls": sorted({normalize_url(u) for e in self.entries for u in e["urls"]}),
        }
