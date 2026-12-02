from typing import Sequence

from app.errors import ConflictError, NotFoundError, ValidationError
from app.extensions import db
from app.models import Category
from app.repositories import CategoryRepository
from app.schemas import AdminCategoryRequest
from app.security.sanitize import plain_text
from app.services.activity_logger import activity_logger
from app.services.slugs import slugify

MAX_CATEGORY_SLUG_LENGTH = 80


class AdminCategoryService:
    def __init__(self, categories: CategoryRepository | None = None) -> None:
        self.categories = categories or CategoryRepository()

    def list_all(self) -> Sequence[Category]:
        return self.categories.list_by_name()

    def get(self, category_id: int) -> Category:
        category = self.categories.get(category_id)
        if category is None:
            raise NotFoundError("We could not find this shelf.")
        return category

    def create(self, data: AdminCategoryRequest) -> Category:
        category = Category()
        self._apply_details(category, data)
        category.slug = self._new_slug(data, category.name)
        self.categories.add(category)
        db.session.commit()
        activity_logger.info("category_created", f"category={category.id} slug={category.slug}")
        return category

    def update(self, category_id: int, data: AdminCategoryRequest) -> Category:
        category = self.get(category_id)
        before = (category.name, category.description)
        self._apply_details(category, data)
        changed = [field for field, old, new in zip(("name", "description"), before, (category.name, category.description)) if old != new]
        db.session.commit()
        activity_logger.info("category_updated", f"category={category.id} changed={','.join(changed) or 'none'}")
        return category

    def delete(self, category_id: int) -> None:
        category = self.get(category_id)
        jar_count = len(category.products)
        if jar_count:
            noun = "jar" if jar_count == 1 else "jars"
            raise ConflictError(f"This shelf still holds {jar_count} {noun}. Move them to another shelf first.")
        slug = category.slug
        self.categories.delete(category)
        db.session.commit()
        activity_logger.info("category_deleted", f"category={category_id} slug={slug}")

    def _apply_details(self, category: Category, data: AdminCategoryRequest) -> None:
        with db.session.no_autoflush:
            name = plain_text(data.name)
            if not name:
                raise ValidationError("Give the shelf a name.")
            if self.categories.name_taken_by_other(name, category.id):
                raise ConflictError(f"Another shelf is already called {name}.")
            category.name = name
            category.description = plain_text(data.description)

    def _new_slug(self, data: AdminCategoryRequest, name: str) -> str:
        slug = data.slug or slugify(name)[:MAX_CATEGORY_SLUG_LENGTH].rstrip("-")
        if not slug:
            raise ValidationError("Choose a web address for this shelf, using letters, numbers and dashes.")
        if self.categories.slug_taken_by_other(slug, None):
            raise ConflictError(f"Another shelf already uses the web address /products?category={slug}.")
        return slug
