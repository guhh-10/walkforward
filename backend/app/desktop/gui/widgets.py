"""Reusable widgets and small form helpers."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


class DataTable(ttk.Frame):
    """A scrollable tree view whose row iid is the entity id."""

    def __init__(
        self,
        master: tk.Misc,
        columns: Sequence[tuple[str, str, int]],
        height: int = 10,
    ) -> None:
        super().__init__(master)
        keys = [key for key, _, _ in columns]
        tree = ttk.Treeview(self, columns=keys, show="headings", height=height)
        for key, heading, width in columns:
            tree.heading(key, text=heading)
            tree.column(key, width=width, anchor="w", stretch=True)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._tree = tree

    @property
    def tree(self) -> ttk.Treeview:
        return self._tree

    def set_rows(
        self, rows: Sequence[Sequence[str]], ids: Sequence[int] | None = None
    ) -> None:
        self._tree.delete(*self._tree.get_children())
        for index, row in enumerate(rows):
            iid = str(ids[index]) if ids is not None else str(index)
            self._tree.insert("", "end", iid=iid, values=list(row))

    def selected_id(self) -> int | None:
        selection = self._tree.selection()
        return int(selection[0]) if selection else None


def make_entry(
    parent: tk.Misc,
    row: int,
    label: str,
    initial: str = "",
    width: int = 26,
) -> ttk.Entry:
    """Add a ``Label: Entry`` row to a grid parent and return the entry."""
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
    entry = ttk.Entry(parent, width=width)
    entry.insert(0, initial)
    entry.grid(row=row, column=1, sticky="ew", pady=3, padx=(8, 0))
    return entry


def make_combo(
    parent: tk.Misc,
    row: int,
    label: str,
    values: Sequence[str],
    initial: str | None = None,
    width: int = 24,
) -> ttk.Combobox:
    """Add a ``Label: Combobox`` row and return the combobox."""
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
    combo = ttk.Combobox(parent, values=list(values), width=width, state="readonly")
    if initial is not None and initial in values:
        combo.set(initial)
    elif values:
        combo.current(0)
    combo.grid(row=row, column=1, sticky="ew", pady=3, padx=(8, 0))
    return combo


def make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    accent: bool = False,
) -> ttk.Button:
    style = "Accent.TButton" if accent else "TButton"
    return ttk.Button(parent, text=text, command=command, style=style)
