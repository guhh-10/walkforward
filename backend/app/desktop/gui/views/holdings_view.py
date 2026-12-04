"""Holdings screen: track portfolio positions and their gain/loss."""

from __future__ import annotations

from tkinter import messagebox, ttk

from app.desktop.gui.validation import (
    parse_amount,
    parse_positive_float,
    require_text,
)
from app.desktop.gui.views.base_view import BaseView
from app.desktop.gui.widgets import DataTable, make_button, make_entry


class HoldingsView(BaseView):
    title = "Holdings"

    def _build(self) -> None:
        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=0, column=0, sticky="nw", padx=(0, 16))
        self._ticker = make_entry(form, 0, "Ticker")
        self._name = make_entry(form, 1, "Name")
        self._shares = make_entry(form, 2, "Shares", "0")
        self._avg_cost = make_entry(form, 3, "Avg cost", "0.00")
        self._price = make_entry(form, 4, "Price", "0.00")
        form.columnconfigure(1, weight=1)
        make_button(form, "Add holding", self._on_add, accent=True).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )
        make_button(form, "Delete selected", self._on_delete).grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=(6, 0)
        )

        table_area = ttk.Frame(self)
        table_area.grid(row=0, column=1, sticky="nsew")
        table_area.columnconfigure(0, weight=1)
        table_area.rowconfigure(0, weight=1)
        self._table = DataTable(
            table_area,
            [
                ("ticker", "Ticker", 80),
                ("name", "Name", 170),
                ("shares", "Shares", 90),
                ("price", "Price", 100),
                ("value", "Market value", 130),
                ("gain", "Gain", 100),
            ],
        )
        self._table.grid(row=0, column=0, sticky="nsew")

        self._total = ttk.Label(self, text="", style="Subtitle.TLabel")
        self._total.grid(row=1, column=1, sticky="w", pady=(8, 0))

    def refresh(self) -> None:
        holdings = self._services.portfolio.list_holdings()
        rows = [
            [
                holding.ticker,
                holding.name,
                f"{holding.shares:g}",
                holding.price.format(),
                holding.market_value().format(),
                f"{holding.gain_pct():+.2f}%",
            ]
            for holding in holdings
        ]
        ids = [holding.identifier or 0 for holding in holdings]
        self._table.set_rows(rows, ids)
        total = self._services.portfolio.total_value().format()
        self._total.configure(text=f"Total portfolio value: {total}")

    # ------------------------------------------------------------------ #
    # Actions
    # ------------------------------------------------------------------ #
    def _on_add(self) -> None:
        def action() -> None:
            self._services.portfolio.create_holding(
                ticker=require_text(self._ticker.get(), "Ticker"),
                name=require_text(self._name.get(), "Name"),
                shares=parse_positive_float(self._shares.get(), "Shares"),
                avg_cost=parse_amount(self._avg_cost.get(), "Avg cost"),
                price=parse_amount(self._price.get(), "Price"),
            )

        if self.run_action(action):
            self.refresh()

    def _on_delete(self) -> None:
        holding_id = self._table.selected_id()
        if holding_id is None:
            messagebox.showinfo(self.title, "Select a holding first.")
            return

        def action() -> None:
            self._services.portfolio.delete_holding(holding_id)

        if self.run_action(action):
            self.refresh()
