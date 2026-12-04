"""GUI views (one per notebook tab)."""

from app.desktop.gui.views.accounts_view import AccountsView
from app.desktop.gui.views.dashboard_view import DashboardView
from app.desktop.gui.views.goals_view import GoalsView
from app.desktop.gui.views.holdings_view import HoldingsView
from app.desktop.gui.views.transactions_view import TransactionsView

__all__ = [
    "AccountsView",
    "DashboardView",
    "GoalsView",
    "HoldingsView",
    "TransactionsView",
]
