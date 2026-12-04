"""Dashboard screen: an at-a-glance summary of the whole workspace.

The view asks :class:`ReportService` for a ready-made
:class:`DashboardSummary` and only *renders* the numbers; every figure is
computed by the domain aggregate, not by the handler.
"""

from __future__ import annotations

from tkinter import ttk

from app.desktop.gui.views.base_view import BaseView
from app.desktop.gui.widgets import DataTable, make_button


class DashboardView(BaseView):
    title = "Dashboard"

    def _build(self) -> None:
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Dashboard", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header,
            text="Net worth, cash flow and category breakdown.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w")
        make_button(header, "Refresh", self.on_show).grid(row=0, column=1, rowspan=2)

        cards = ttk.Frame(self)
        cards.grid(row=1, column=0, sticky="ew", pady=(16, 8))
        self._card_values: list[ttk.Label] = []
        self._card_labels: list[str] = []

        body = ttk.Frame(self)
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        ttk.Label(body, text="Spending by category", style="Subtitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(8, 4)
        )
        self._table = DataTable(
            body,
            [
                ("category", "Category", 280),
                ("total", "Total", 140),
            ],
            height=9,
        )
        self._table.grid(row=1, column=0, columnspan=2, sticky="nsew")

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self._cards = cards

    def refresh(self) -> None:
        summary = self._services.reports.dashboard_summary()
        rows = summary.rows()
        self._render_cards(rows)

        breakdown = self._services.reports.category_breakdown()
        table_rows = [
            [name, amount.format(summary.currency_symbol)]
            for name, amount in reversed(breakdown)
        ]
        self._table.set_rows(table_rows)

    def _render_cards(self, rows: list[tuple[str, str]]) -> None:
        """Lay out the summary rows as label/value cards (built once)."""
        if not self._card_values:
            for index, (label, _value) in enumerate(rows):
                card = ttk.Frame(self._cards, style="Card.TFrame", padding=(16, 12))
                card.grid(
                    row=index // 3,
                    column=index % 3,
                    sticky="nsew",
                    padx=6,
                    pady=6,
                )
                value = ttk.Label(card, text="", style="CardValue.TLabel")
                value.pack(anchor="w")
                ttk.Label(card, text=label, style="CardLabel.TLabel").pack(anchor="w")
                self._card_values.append(value)
                self._card_labels.append(label)
            for column in range(3):
                self._cards.columnconfigure(column, weight=1)

        for value_label, (_label, value) in zip(self._card_values, rows, strict=True):
            value_label.configure(text=value)
