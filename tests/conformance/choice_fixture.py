from pydantic import JsonValue

from .fixtures import Document, Documents


class ChoiceDocuments(Documents):
    def read(self, document: Document) -> dict[str, JsonValue]:
        body = super().read(document)
        if document == Document.MODEL:
            body["types"].extend(super().read(Document.CHOICE_TYPES)["types"])
        return body
