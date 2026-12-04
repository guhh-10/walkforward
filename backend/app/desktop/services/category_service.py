"""Category use-cases."""

from __future__ import annotations

from app.desktop.domain.category import Category
from app.desktop.domain.errors import DuplicateError, NotFoundError
from app.desktop.repositories.base import Repository


class CategoryService:
    """Create, list and delete categories."""

    def __init__(self, categories: Repository[Category]) -> None:
        self._categories = categories

    def list_categories(self, category_type: str | None = None) -> list[Category]:
        categories = self._categories.list_all()
        if category_type is None:
            return categories
        return [c for c in categories if c.category_type == category_type]

    def get_category(self, category_id: int) -> Category:
        category = self._categories.get(category_id)
        if category is None:
            raise NotFoundError(f"Category {category_id} not found.")
        return category

    def create_category(self, *, name: str, category_type: str) -> Category:
        existing = {
            (c.name.lower(), c.category_type) for c in self._categories.list_all()
        }
        if (name.strip().lower(), category_type) in existing:
            raise DuplicateError(f"A {category_type} category '{name}' already exists.")
        category = Category(name=name, category_type=category_type)
        category.validate()
        return self._categories.add(category)

    def delete_category(self, category_id: int) -> None:
        self._categories.delete(category_id)
