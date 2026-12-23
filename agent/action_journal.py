"""Pixie's action journal: what she did on the PC, what she is doing right now.

Why:
* Status on the panel: what Pixie is doing now, what she did last, a short history.
* A summary for the model after reconnecting to Gemini without a saved context, so that nothing is done twice.
* Notes for the model about things that happened outside the voice dialog.

The module does not depend on Gemini or Tk. Everything is thread-safe.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

# Tool -> category (act_* translation key in localization.py). Tools that only read are not listed.
JOURNAL_TOOLS: dict[str, str] = {
    "open_app": "act_app",
    "open_url": "act_site",
    "type_text": "act_text",
    "press_key": "act_key",
    "click_target": "act_click",
    "window_control": "act_window",
    "manage_file": "act_file",
    "execute_terminal_command": "act_command",
    "generate_image": "act_make",
    "generate_texture": "act_make",
    "generate_sound": "act_make",
}

# Actions that only read (for tools with an action parameter).
READ_ONLY_ACTIONS = {"list", "read", "status", "find", "look"}

# Where to take the object name for the label from: the first non-empty argument.
_TARGET_ARGS = ("name", "target", "path", "url", "window", "key")

# Short English names for the summary the model sees.
_MODEL_NAMES = {
    "act_app": "opened a program", "act_site": "opened a website", "act_text": "typed text", "act_key": "pressed keys",
    "act_click": "cursor action", "act_window": "window action", "act_file": "file change",
    "act_command": "terminal command", "act_make": "made a file",
}


def _target(args: dict | None) -> str:
    for key in _TARGET_ARGS:
        value = str((args or {}).get(key) or "").strip()
        if value:
            value = value.replace("\\", "/").rstrip("/")
            if key == "url":
                return value.split("://", 1)[-1].split("/", 1)[0].removeprefix("www.")[:40]
            return value.rsplit("/", 1)[-1][:40]
    return ""


@dataclass
class Entry:
    id: int
    turn: int
    tool: str
    category: str              # act_* key (the panel translates it into the UI language)
    target: str                # what it was done to: Discord, notes.txt…
    started: float = field(default_factory=time.time)
    finished: float = 0.0
    state: str = "running"     # running | done | failed
    detail: str = ""

    @property
    def model_label(self) -> str:
        name = _MODEL_NAMES.get(self.category, self.category)
        return f"{name} {self.target}".strip()


class Journal:
    def __init__(self, size: int = 60) -> None:
        self._lock = threading.RLock()
        self._entries: deque[Entry] = deque(maxlen=size)
        self._listeners: list[Callable[[], None]] = []
        self._notes: list[str] = []
        self._next_id = 1
        self._turn = 1
        self._activity: str | None = None
        self._version = 0
        # Last message for the panel: (kind, text, time). Kind: ok | info | error.
        self.flash: tuple[str, str, float] | None = None

    # ---------- subscription (panel) ----------
    def subscribe(self, callback: Callable[[], None]) -> None:
        with self._lock:
            self._listeners.append(callback)

    def _notify(self) -> None:
        with self._lock:
            self._version += 1
        for cb in list(self._listeners):
            try:
                cb()
            except Exception:
                pass

    @property
    def version(self) -> int:
        """Grows on every change: the panel redraws only when it does."""
        return self._version

    # ---------- recording ----------
    def classify(self, tool: str, args: dict | None = None) -> str | None:
        """The act_* category of a call that does something, None for a read-only one."""
        if str((args or {}).get("action", "")).strip().lower() in READ_ONLY_ACTIONS:
            return None
        return JOURNAL_TOOLS.get(tool)

    def begin(self, tool: str, args: dict | None = None) -> Entry | None:
        category = self.classify(tool, args)
        entry = None
        with self._lock:
            self._activity = tool
            if category is not None:
                entry = Entry(self._next_id, self._turn, tool, category, _target(args))
                self._next_id += 1
                self._entries.append(entry)
        self._notify()
        return entry

    def finish(self, entry: Entry | None, result: str) -> None:
        with self._lock:
            self._activity = None
            if entry is not None:
                entry.state = "failed" if str(result).lstrip().startswith(("❌", "⛔")) else "done"
                entry.finished = time.time()
                entry.detail = _short(result)
        self._notify()

    def end_turn(self) -> None:
        """The model's turn is over: the user's next command is a new group."""
        with self._lock:
            self._activity = None
            if self._entries and self._entries[-1].turn == self._turn:
                self._turn += 1
        self._notify()

    # ---------- reading ----------
    def activity(self) -> str | None:
        """Name of the tool running right now (or None)."""
        return self._activity

    def running(self) -> Entry | None:
        with self._lock:
            for entry in reversed(self._entries):
                if entry.state == "running":
                    return entry
        return None

    def last(self, n: int = 5) -> list[Entry]:
        with self._lock:
            return list(self._entries)[-n:]

    def summary(self, limit: int = 12) -> str:
        """Short history for the model after reconnecting without a saved context."""
        with self._lock:
            rows = [e for e in self._entries if e.state in ("done", "failed")][-limit:]
        return "\n".join(f"- #{e.id} {e.tool} ({e.model_label}): {e.state}. {e.detail}" for e in rows)

    def show_flash(self, kind: str, text: str) -> None:
        """A short message on the panel island (kind: ok | info | error)."""
        with self._lock:
            self.flash = (kind, str(text)[:160], time.time())
        self._notify()

    # ---------- notes for the model ----------
    def add_note(self, text: str) -> None:
        """An event outside the voice dialog. Passed to the model together with the next tool result."""
        with self._lock:
            self._notes.append(text)

    def take_notes(self) -> list[str]:
        with self._lock:
            notes, self._notes = self._notes, []
        return notes


def _short(result: str, limit: int = 140) -> str:
    text = " ".join(str(result).split())
    return text[:limit] + ("…" if len(text) > limit else "")


journal = Journal()
