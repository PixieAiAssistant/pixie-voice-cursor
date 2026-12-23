"""Resource locks: who is working on which files right now.

Why: Pixie (the voice model) and the second brain (the background heavy-lifting agent) can work at the same
time. The second brain holds locks on the zone of its task (files, folders, the build). Before every MODIFYING
tool call Pixie asks this module whether the call touches a locked zone; if it does, the call is not run and
Pixie tells the user that the second brain is busy with it.

Resource keys (strings):
  file:<absolute path, lower case, forward slashes>   a file or a whole folder (prefix match)
  task:build                                          compiling a project

Owners are strings like "claude:3" or "pixie:active:7". An owner never conflicts with itself or with its
own sub-owners ("pixie" ignores "pixie:active:7"), so Pixie's parallel calls do not block each other.

The module has no dependencies on Gemini or Tk and is fully thread-safe.
"""

from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------


def file_key(path: str) -> str:
    """'D:\\Proj\\Source\\' -> 'file:d:/proj/source'."""
    text = str(path or "").strip().strip('"').strip("'")
    if not text:
        return ""
    try:
        text = os.path.abspath(os.path.expandvars(os.path.expanduser(text)))
    except (OSError, ValueError):
        pass
    text = text.replace("\\", "/").rstrip("/").lower()
    return "file:" + text


BUILD = "task:build"


def normalize(resource: str) -> str:
    """Accepts a ready key or a loose description from the model and returns a key ('' if empty)."""
    text = str(resource or "").strip()
    if not text:
        return ""
    low = text.lower()
    if low.startswith(("file:", "task:")):
        kind, _, rest = text.partition(":")
        return file_key(rest) if kind.lower() == "file" else "task:" + rest.strip().lower()
    if low in ("build", "compile", "c++ build"):
        return BUILD
    return file_key(text)


def _path_overlap(a: str, b: str) -> bool:
    """'d:/p/source' and 'd:/p/source/x.cpp' overlap; 'd:/p/src' and 'd:/p/source' do not."""
    if a == b:
        return True
    return b.startswith(a + "/") or a.startswith(b + "/")


def overlaps(a: str, b: str) -> bool:
    """Do two resource keys conflict?"""
    if not a or not b:
        return False
    ka, _, ra = a.partition(":")
    kb, _, rb = b.partition(":")
    if ka != kb:
        return False
    if ka == "file":
        return _path_overlap(ra, rb)
    return ra == rb


# ---------------------------------------------------------------------------
# Lock manager
# ---------------------------------------------------------------------------


@dataclass
class Conflict:
    owner: str          # e.g. "claude:3"
    label: str          # human title of the owner's task
    held: str           # the resource the owner holds
    requested: str      # the resource that was asked for

    def describe(self) -> str:
        return f"{_pretty(self.held)} (held by {self.owner}: {self.label})"


@dataclass
class _Hold:
    owner: str
    label: str
    resources: set[str] = field(default_factory=set)
    since: float = field(default_factory=time.time)


def _pretty(resource: str) -> str:
    kind, _, rest = resource.partition(":")
    if kind == "file":
        return rest
    return {"build": "the build"}.get(rest, resource)


class LockManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._holds: dict[str, _Hold] = {}

    @property
    def mutex(self) -> threading.RLock:
        """Hold it to make a check + hold sequence atomic (re-entrant)."""
        return self._lock

    def conflict_for(self, resources, owner: str | None = None) -> Conflict | None:
        """The first lock held by SOMEONE ELSE that overlaps one of the resources (or None)."""
        wanted = [r for r in (normalize(x) for x in resources or []) if r]
        with self._lock:
            for hold in self._holds.values():
                if same_family(hold.owner, owner):
                    continue
                for held in hold.resources:
                    for req in wanted:
                        if overlaps(held, req):
                            return Conflict(hold.owner, hold.label, held, req)
        return None

    def acquire(self, owner: str, resources, label: str = "") -> Conflict | None:
        """All-or-nothing: takes every resource or none (returns the conflict). Re-entrant per owner."""
        wanted = {r for r in (normalize(x) for x in resources or []) if r}
        with self._lock:
            conflict = self.conflict_for(wanted, owner=owner)
            if conflict is not None:
                return conflict
            hold = self._holds.get(owner)
            if hold is None:
                hold = self._holds[owner] = _Hold(owner, label or owner)
            elif label:
                hold.label = label
            hold.resources |= wanted
        return None

    def hold(self, owner: str, resources, label: str = "") -> None:
        """Adds resources without a conflict check (the caller checked under `mutex`)."""
        wanted = {r for r in (normalize(x) for x in resources or []) if r}
        with self._lock:
            hold = self._holds.setdefault(owner, _Hold(owner, label or owner))
            hold.resources |= wanted

    def release(self, owner: str) -> None:
        with self._lock:
            self._holds.pop(owner, None)

    def held_by(self, owner: str) -> set[str]:
        with self._lock:
            hold = self._holds.get(owner)
            return set(hold.resources) if hold else set()

    def covers(self, owner: str, resources) -> bool:
        """True if every resource is inside a zone the owner already holds."""
        held = self.held_by(owner)
        for res in (normalize(x) for x in resources or []):
            if not res:
                continue
            if not any(_covers(h, res) for h in held):
                return False
        return True

    def snapshot(self) -> list[dict]:
        with self._lock:
            return [{"owner": h.owner, "label": h.label, "resources": sorted(h.resources), "since": h.since}
                    for h in self._holds.values()]

    def any_held(self) -> bool:
        with self._lock:
            return bool(self._holds)


def same_family(holder: str, owner: str | None) -> bool:
    """'pixie' and 'pixie:active:3' are one family; 'claude:1' and 'claude:12' are not."""
    if owner is None:
        return False
    return holder == owner or holder.startswith(owner + ":")


def _covers(held: str, res: str) -> bool:
    kh, _, rh = held.partition(":")
    kr, _, rr = res.partition(":")
    if kh != kr:
        return False
    if kh == "file":
        return rr == rh or rr.startswith(rh + "/")
    return rh == rr


locks = LockManager()


# ---------------------------------------------------------------------------
# Which resources a tool call touches
# ---------------------------------------------------------------------------

_READ_ACTIONS = {"list", "read", "find", "status"}
_BUILD_RE = re.compile(r"(build\.bat|msbuild|\bdevenv\b|\bcmake\b|\bninja\b|dotnet build)",
                       re.IGNORECASE)


def tool_resources(name: str, args: dict | None) -> list[str]:
    """Resources a tool call WRITES to ([] = read-only or not tracked)."""
    args = dict(args or {})
    action = str(args.get("action") or "").strip().lower()
    if action in _READ_ACTIONS:
        return []
    if name == "manage_file" and action in ("write", "delete", "rename", "mkdir"):
        return [file_key(str(args.get("path") or ""))]
    return []


_TRUE_WORDS = ("1", "true", "yes", "y", "on", "да", "так", "ja", "oui", "si", "sí", "是")


def truthy(value) -> bool:
    """Boolean from a tool argument or config value: only a real True/'true'/'1'/'yes' is True.

    Models and MCP clients send flags as strings ('false', '0'): the built-in bool('false') is True,
    which does the opposite of what the user asked for.
    None, '', 'false', '0', 'no', 'off' and anything unknown are False.
    """
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in _TRUE_WORDS
    return bool(value)


# Older callers (and tests) use the private name.
_truthy = truthy


def terminal_conflict(command: str, owner: str | None = None, manager: LockManager | None = None) -> Conflict | None:
    """A shell command conflicts if it names a locked file/folder or starts a build while the build is locked."""
    mgr = manager or locks
    text = str(command or "")
    low = text.replace("\\", "/").lower()
    for hold in mgr.snapshot():
        if same_family(hold["owner"], owner):
            continue
        for held in hold["resources"]:
            kind, _, rest = held.partition(":")
            if kind == "file" and rest and rest in low:
                return Conflict(hold["owner"], hold["label"], held, "terminal command")
            if held == BUILD and _BUILD_RE.search(text):
                return Conflict(hold["owner"], hold["label"], held, "build command")
    return None
