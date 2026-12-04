"""Account use-cases: create, adjust balances and remove accounts."""

from __future__ import annotations

from app.desktop.domain.account import Account, build_account
from app.desktop.domain.errors import NotFoundError, ValidationError
from app.desktop.domain.money import Money
from app.desktop.repositories.base import Repository


class AccountService:
    """Coordinates account CRUD on top of an injected repository (DIP)."""

    def __init__(self, accounts: Repository[Account]) -> None:
        self._accounts = accounts

    def list_accounts(self) -> list[Account]:
        return self._accounts.list_all()

    def get_account(self, account_id: int) -> Account:
        account = self._accounts.get(account_id)
        if account is None:
            raise NotFoundError(f"Account {account_id} not found.")
        return account

    def create_account(
        self,
        *,
        name: str,
        account_type: str,
        balance: Money,
        institution: str | None = None,
        apy_bps: float = 0.0,
        is_active: bool = True,
    ) -> Account:
        account = build_account(
            account_type=account_type,
            name=name,
            balance=balance,
            institution=institution,
            apy_bps=apy_bps,
            is_active=is_active,
        )
        account.validate()
        return self._accounts.add(account)

    def deposit(self, account_id: int, amount: Money) -> Account:
        account = self.get_account(account_id)
        account.deposit(amount)
        return self._accounts.update(account)

    def withdraw(self, account_id: int, amount: Money) -> Account:
        account = self.get_account(account_id)
        account.withdraw(amount)
        return self._accounts.update(account)

    def rename(self, account_id: int, name: str) -> Account:
        if not name.strip():
            raise ValidationError("Account name must not be empty.")
        account = self.get_account(account_id)
        account.name = name
        return self._accounts.update(account)

    def delete_account(self, account_id: int) -> None:
        self._accounts.delete(account_id)
