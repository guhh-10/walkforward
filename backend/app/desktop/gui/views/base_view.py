"""The abstract base every view inherits from.

A view only *collects* input, calls a service and refreshes. It never mutates
domain objects or touches a repository, so no business logic lives in the
event handlers.
"""

from __future__ import annotations

import tkinter as tk
from abc import ABC, abstractmethod
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from app.desktop.domain.errors import AppError

if TYPE_CHECKING:
    from collections.abc import Callable

    from app.desktop.services.container import ServiceContainer

    Result = Callable[[], object]


class BaseView(ttk.Frame, ABC):
    """Abstract notebook tab with a uniform refresh lifecycle."""

    title = "View"

    def __init__(self, master: tk.Misc, services: ServiceContainer) -> None:
        super().__init__(master, padding=18)
        self._services = services
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._build()

    @abstractmethod
    def _build(self) -> None:
        """Create the widgets for this view."""

    @abstractmethod
    def refresh(self) -> None:
        """Reload data from the services into the widgets."""

    # ------------------------------------------------------------------ #
    # Shared lifecycle / error surfacing
    # ------------------------------------------------------------------ #
    def on_show(self) -> None:
        """Called by the shell whenever the tab becomes visible."""
        try:
            self.refresh()
        except AppError as error:
            messagebox.showerror(self.title, error.message)

    def run_action(self, action: Result) -> bool:
        """Run a service call, surfacing domain errors as dialogs.

        Returns ``True`` when the action succeeded, so callers can refresh.
        """
        try:
            action()
        except AppError as error:
            messagebox.showerror(self.title, error.message)
            return False
        return True
