import pytest

from ...fixtures import Document, Documents


@pytest.fixture(scope="module")
def project_document() -> Document:
    return Document.CALLABLE_CLASS


@pytest.fixture(scope="module")
def documents() -> Documents:
    return Documents(vocabulary="v2")
