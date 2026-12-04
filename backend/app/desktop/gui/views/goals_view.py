"""Goals screen: create savings goals and fund them with contributions.

Each contribution is added through :class:`GoalService`, which uses the
domain's composition (a :class:`Goal` owns its :class:`GoalContribution`
objects); the handler only reads widgets and delegates.
"""

from __future__ import annotations

import datetime as dt
from tkinter import messagebox, ttk

from app.desktop.gui.validation import (
    parse_amount,
    parse_optional_amount,
    parse_optional_date,
    require_text,
)
from app.desktop.gui.views.base_view import BaseView
from app.desktop.gui.widgets import DataTable, make_button, make_entry


class GoalsView(BaseView):
    title = "Goals"

    def _build(self) -> None:
        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=0, column=0, sticky="nw", padx=(0, 16))
        ttk.Label(form, text="New goal", style="CardLabel.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        self._name = make_entry(form, 1, "Name")
        self._target = make_entry(form, 2, "Target", "0.00")
        self._monthly = make_entry(form, 3, "Monthly", "0.00")
        self._date = make_entry(form, 4, "Target date", "")
        form.columnconfigure(1, weight=1)
        make_button(form, "Add goal", self._on_add, accent=True).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        ttk.Separator(form, orient="horizontal").grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=12
        )
        ttk.Label(form, text="Contribute to selected", style="CardLabel.TLabel").grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        self._contribution_amount = make_entry(form, 8, "Amount", "0.00")
        self._contribution_date = make_entry(
            form, 9, "Date", dt.date.today().isoformat()
        )
        make_button(form, "Add contribution", self._on_contribute).grid(
            row=10, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )
        make_button(form, "Delete selected", self._on_delete).grid(
            row=11, column=0, columnspan=2, sticky="ew", pady=(6, 0)
        )

        table_area = ttk.Frame(self)
        table_area.grid(row=0, column=1, sticky="nsew")
        table_area.columnconfigure(0, weight=1)
        table_area.rowconfigure(0, weight=1)
        self._table = DataTable(
            table_area,
            [
                ("name", "Goal", 170),
                ("target", "Target", 110),
                ("funded", "Funded", 110),
                ("progress", "Progress", 90),
                ("monthly", "Monthly", 110),
                ("status", "Status", 100),
            ],
        )
        self._table.grid(row=0, column=0, sticky="nsew")

    def refresh(self) -> None:
        today = dt.date.today()
        goals = self._services.goals.list_goals()
        rows = [
            [
                goal.name,
                goal.target.format(),
                goal.current.format(),
                f"{goal.progress_pct():.1f}%",
                goal.monthly_allocation.format(),
                "on track" if goal.is_on_track(today) else "behind",
            ]
            for goal in goals
        ]
        ids = [goal.identifier or 0 for goal in goals]
        self._table.set_rows(rows, ids)

    # ------------------------------------------------------------------ #
    # Actions
    # ------------------------------------------------------------------ #
    def _on_add(self) -> None:
        def action() -> None:
            self._services.goals.create_goal(
                name=require_text(self._name.get(), "Name"),
                target=parse_amount(self._target.get(), "Target"),
                monthly_allocation=parse_optional_amount(
                    self._monthly.get(), "Monthly"
                ),
                target_date=parse_optional_date(self._date.get(), "Target date"),
            )

        if self.run_action(action):
            self.refresh()

    def _on_contribute(self) -> None:
        goal_id = self._table.selected_id()
        if goal_id is None:
            messagebox.showinfo(self.title, "Select a goal first.")
            return

        def action() -> None:
            self._services.goals.add_contribution(
                goal_id,
                amount=parse_amount(self._contribution_amount.get(), "Amount"),
                contribution_date=parse_optional_date(
                    self._contribution_date.get(), "Date"
                )
                or dt.date.today(),
            )

        if self.run_action(action):
            self.refresh()

    def _on_delete(self) -> None:
        goal_id = self._table.selected_id()
        if goal_id is None:
            messagebox.showinfo(self.title, "Select a goal first.")
            return

        def action() -> None:
            self._services.goals.delete_goal(goal_id)

        if self.run_action(action):
            self.refresh()
