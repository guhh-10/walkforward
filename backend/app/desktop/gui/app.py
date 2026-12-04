"""Desktop application shell.

The shell owns the window and the notebook; each tab is a :class:`BaseView`.
When the active tab changes it calls ``on_show`` on that view, so a screen
always reloads its data when the user navigates to it. No business logic lives
here either — the shell only wires widgets to views.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app.desktop.gui.theme import apply_theme
from app.desktop.gui.views import (
    AccountsView,
    DashboardView,
    GoalsView,
    HoldingsView,
    TransactionsView,
)
from app.desktop.gui.views.base_view import BaseView
from app.desktop.services.container import ServiceContainer, build_services


class DesktopApp:
    """The root window: a notebook of views bound to the service container."""

    def __init__(
        self,
        root: tk.Tk,
        services: ServiceContainer | None = None,
    ) -> None:
        self._root = root
        self._services = services or build_services()

        root.title("WalkForward — Personal Finance Desktop")
        root.geometry("1080x680")
        root.minsize(880, 560)
        apply_theme(root)

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=12, pady=12)
        self._notebook = notebook

        self._views: list[BaseView] = [
            DashboardView(notebook, self._services),
            AccountsView(notebook, self._services),
            TransactionsView(notebook, self._services),
            GoalsView(notebook, self._services),
            HoldingsView(notebook, self._services),
        ]
        for view in self._views:
            notebook.add(view, text=view.title)

        notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    # ------------------------------------------------------------------ #
    # Navigation
    # ------------------------------------------------------------------ #
    def _on_tab_changed(self, _event: object) -> None:
        self._active_view().on_show()

    def _active_view(self) -> BaseView:
        index = self._notebook.index(self._notebook.select())
        return self._views[index]

    def start(self) -> None:
        """Show the first view and enter the Tk main loop."""
        self._views[0].on_show()
        self._root.mainloop()


def main() -> None:
    """Entry point used by ``python -m app.desktop``."""
    root = tk.Tk()
    app = DesktopApp(root)
    app.start()


if __name__ == "__main__":  # pragma: no cover - manual launch
    main()
