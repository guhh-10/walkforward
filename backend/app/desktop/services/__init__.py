"""Application service layer: thin orchestration over domain + repositories."""

from app.desktop.services.account_service import AccountService
from app.desktop.services.category_service import CategoryService
from app.desktop.services.container import ServiceContainer, build_services
from app.desktop.services.goal_service import GoalService
from app.desktop.services.portfolio_service import PortfolioService
from app.desktop.services.report_service import DashboardSummary, ReportService
from app.desktop.services.transaction_service import TransactionService

__all__ = [
    "AccountService",
    "CategoryService",
    "DashboardSummary",
    "GoalService",
    "PortfolioService",
    "ReportService",
    "ServiceContainer",
    "TransactionService",
    "build_services",
]
