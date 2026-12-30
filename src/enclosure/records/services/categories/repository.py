from dataclasses import dataclass, field

from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from pydantic import JsonValue
from wireup import injectable

from ....shared.models import DjangoRepository
from ...errors import RecordsError
from ...models import Category, CategorySchemaRevision, RecordVersion


@injectable
@dataclass
class CategoryRepository(DjangoRepository):
    model: type[Category] = field(default=Category, init=False)

    @transaction.atomic
    def save(self, title: str, content_schema: dict[str, JsonValue]) -> Category:
        try:
            with transaction.atomic():
                category = super().save(
                    title=title,
                    content_schema=content_schema,
                    schema_version=1,
                )
                CategorySchemaRevision.objects.create(
                    category=category,
                    version=category.schema_version,
                    content_schema=content_schema,
                )
        except IntegrityError as error:
            raise RecordsError("A category with this title already exists.") from error
        return category

    def update(self, id: str, title: str) -> Category:
        category = self.get(id)
        category.title = title
        try:
            with transaction.atomic():
                category.save(update_fields=("title",))
        except IntegrityError as error:
            raise RecordsError("A category with this title already exists.") from error
        return category

    def get_for_update(self, id: str) -> Category:
        return self.model.objects.select_for_update().get(pk=id)

    def members(self, category: Category) -> tuple[tuple[str, str, int, int], ...]:
        return tuple(category.records.order_by("id").values_list("id", "title", "revision", "schema_version"))

    @transaction.atomic
    def update_content_schema(
        self,
        category: Category,
        content_schema: dict[str, JsonValue],
    ) -> CategorySchemaRevision:
        if (
            category.records.exists()
            or RecordVersion.objects.filter(
                document__category__id=category.id, document__schema_version=category.schema_version
            ).exists()
        ):
            category.schema_version += 1
            revision = CategorySchemaRevision.objects.create(
                category=category,
                version=category.schema_version,
                content_schema=content_schema,
            )
        else:
            revision = self.get_revision(category.id, category.schema_version)
            revision.content_schema = content_schema
            revision.save(update_fields=("content_schema",))

        category.content_schema = content_schema
        category.save(update_fields=("content_schema", "schema_version"))
        return revision

    def get_revision(self, category_id: str, version: int) -> CategorySchemaRevision:
        return CategorySchemaRevision.objects.get(category_id=category_id, version=version)

    def delete(self, id: str) -> None:
        try:
            with transaction.atomic():
                self.get(id).delete()
        except ProtectedError as error:
            raise RecordsError("A category assigned to records cannot be deleted.") from error
