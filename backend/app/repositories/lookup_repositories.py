from typing import Sequence

from sqlalchemy import func, select

from app.models import Category, Ingredient, OrderStatus, OrderStatusCode, Role, RoleName
from app.repositories.base import SqlAlchemyRepository


class RoleRepository(SqlAlchemyRepository[Role]):
    model = Role

    def get_by_name(self, name: RoleName) -> Role | None:
        return self.find_one_by(name=name.value)


class OrderStatusRepository(SqlAlchemyRepository[OrderStatus]):
    model = OrderStatus

    def get_by_code(self, code: OrderStatusCode) -> OrderStatus | None:
        return self.find_one_by(code=code.value)


class CategoryRepository(SqlAlchemyRepository[Category]):
    model = Category

    def get_by_slug(self, slug: str) -> Category | None:
        return self.find_one_by(slug=slug)

    def list_by_name(self) -> Sequence[Category]:
        return self.session.scalars(select(Category).order_by(Category.name)).all()

    def name_taken_by_other(self, name: str, category_id: int | None) -> bool:
        return self._taken(func.lower(Category.name) == name.lower(), category_id)

    def slug_taken_by_other(self, slug: str, category_id: int | None) -> bool:
        return self._taken(Category.slug == slug, category_id)

    def _taken(self, condition, category_id: int | None) -> bool:
        statement = select(Category.id).where(condition)
        if category_id is not None:
            statement = statement.where(Category.id != category_id)
        return self.session.scalar(statement.limit(1)) is not None


class IngredientRepository(SqlAlchemyRepository[Ingredient]):
    model = Ingredient

    def get_by_name(self, name: str) -> Ingredient | None:
        return self.find_one_by(name=name)

    def get_or_create(self, name: str) -> Ingredient:
        return self.get_by_name(name) or self.add(Ingredient(name=name))
