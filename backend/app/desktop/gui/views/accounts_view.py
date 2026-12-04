"""Accounts screen: create and remove accounts."""

from __future__ import annotations

from tkinter import messagebox, ttk

from app.desktop.domain.account import ACCOUNT_TYPES
from app.desktop.gui.validation import parse_amount, parse_optional_float, require_text
from app.desktop.gui.views.base_view import BaseView
from app.desktop.gui.widgets import DataTable, make_button, make_combo, make_entry


class AccountsView(BaseView):
    title = "Accounts"

    def _build(self) -> None:
        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=0, column=0, sticky="nw", padx=(0, 16))
        self._name = make_entry(form, 0, "Name")
        self._type = make_combo(form, 1, "Type", ACCOUNT_TYPES, initial="checking")
        self._institution = make_entry(form, 2, "Institution")
        self._balance = make_entry(form, 3, "Balance", "0.00")
        self._apy = make_entry(form, 4, "APY (bps)", "0")
        form.columnconfigure(1, weight=1)
        make_button(form, "Add account", self._on_add, accent=True).grid(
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
                ("name", "Name", 180),
                ("type", "Type", 90),
                ("institution", "Institution", 150),
                ("balance", "Balance", 120),
                ("apy", "APY", 70),
            ],
        )
        self._table.grid(row=0, column=0, sticky="nsew")

    def refresh(self) -> None:
        accounts = self._services.accounts.list_accounts()
        rows = [
            [
                account.name,
                account.account_type,
                account.institution or "—",
                account.balance.format(),
                f"{account.apy_bps:.0f}",
            ]
            for account in accounts
        ]
        ids = [account.identifier or 0 for account in accounts]
        self._table.set_rows(rows, ids)

    def _on_add(self) -> None:
        def action() -> None:
            self._services.accounts.create_account(
                name=require_text(self._name.get(), "Name"),
                account_type=self._type.get(),
                balance=parse_amount(self._balance.get(), "Balance"),
                institution=self._institution.get().strip() or None,
                apy_bps=parse_optional_float(self._apy.get(), "APY") or 0.0,
            )

        if self.run_action(action):
            self.refresh()

    def _on_delete(self) -> None:
        account_id = self._table.selected_id()
        if account_id is None:
            messagebox.showinfo(self.title, "Select an account first.")
            return

        def action() -> None:
            self._services.accounts.delete_account(account_id)

        if self.run_action(action):
            self.refresh()
