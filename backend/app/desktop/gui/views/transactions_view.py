"""Transactions screen: record and review the income/expense ledger."""

from __future__ import annotations

import datetime as dt
from tkinter import messagebox, ttk

from app.desktop.domain.errors import ValidationError
from app.desktop.domain.transaction import TRANSACTION_TYPES
from app.desktop.gui.validation import parse_amount, parse_date, require_text
from app.desktop.gui.views.base_view import BaseView
from app.desktop.gui.widgets import DataTable, make_button, make_combo, make_entry


class TransactionsView(BaseView):
    title = "Transactions"

    def _build(self) -> None:
        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=0, column=0, sticky="nw", padx=(0, 16))
        self._type = make_combo(form, 0, "Type", TRANSACTION_TYPES, initial="expense")
        self._amount = make_entry(form, 1, "Amount", "0.00")
        self._date = make_entry(form, 2, "Date", dt.date.today().isoformat())
        self._description = make_entry(form, 3, "Description")
        self._category = make_combo(form, 4, "Category", [])
        self._account = make_combo(form, 5, "Account", ["(none)"])
        self._note = make_entry(form, 6, "Note")
        form.columnconfigure(1, weight=1)
        self._type.bind("<<ComboboxSelected>>", self._on_type_changed)
        make_button(form, "Add transaction", self._on_add, accent=True).grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )
        make_button(form, "Delete selected", self._on_delete).grid(
            row=8, column=0, columnspan=2, sticky="ew", pady=(6, 0)
        )

        table_area = ttk.Frame(self)
        table_area.grid(row=0, column=1, sticky="nsew")
        table_area.columnconfigure(0, weight=1)
        table_area.rowconfigure(0, weight=1)
        self._table = DataTable(
            table_area,
            [
                ("date", "Date", 100),
                ("type", "Type", 80),
                ("description", "Description", 190),
                ("category", "Category", 130),
                ("amount", "Amount", 110),
            ],
        )
        self._table.grid(row=0, column=0, sticky="nsew")

        self._category_lookup: dict[str, int] = {}
        self._account_lookup: dict[str, int] = {}

    # ------------------------------------------------------------------ #
    # Data
    # ------------------------------------------------------------------ #
    def refresh(self) -> None:
        self._all_categories = self._services.categories.list_categories()
        self._reload_categories()

        accounts = self._services.accounts.list_accounts()
        self._account_lookup = {a.name: (a.identifier or 0) for a in accounts}
        self._account["values"] = ["(none)", *self._account_lookup]

        transactions = self._services.transactions.list_transactions()
        rows = [
            [
                txn.date.isoformat(),
                txn.transaction_type,
                txn.name,
                txn.category.name if txn.category else "—",
                txn.signed_amount().format(),
            ]
            for txn in transactions
        ]
        ids = [txn.identifier or 0 for txn in transactions]
        self._table.set_rows(rows, ids)

    def _reload_categories(self) -> None:
        kind = self._type.get()
        categories = [c for c in self._all_categories if c.category_type == kind]
        self._category_lookup = {c.name: (c.identifier or 0) for c in categories}
        self._category["values"] = list(self._category_lookup)
        if categories:
            self._category.current(0)
        else:
            self._category.set("")

    def _on_type_changed(self, _event: object) -> None:
        self._reload_categories()

    # ------------------------------------------------------------------ #
    # Actions
    # ------------------------------------------------------------------ #
    def _on_add(self) -> None:
        def action() -> None:
            category_id = self._category_lookup.get(self._category.get())
            if category_id is None:
                raise ValidationError("Pick a category (create one on Settings).")
            account_id = self._account_lookup.get(self._account.get())
            self._services.transactions.create_transaction(
                description=require_text(self._description.get(), "Description"),
                amount=parse_amount(self._amount.get(), "Amount"),
                transaction_type=self._type.get(),
                txn_date=parse_date(self._date.get(), "Date"),
                category_id=category_id,
                account_id=account_id,
                note=self._note.get().strip() or None,
            )

        if self.run_action(action):
            self.refresh()

    def _on_delete(self) -> None:
        transaction_id = self._table.selected_id()
        if transaction_id is None:
            messagebox.showinfo(self.title, "Select a transaction first.")
            return

        def action() -> None:
            self._services.transactions.delete_transaction(transaction_id)

        if self.run_action(action):
            self.refresh()
