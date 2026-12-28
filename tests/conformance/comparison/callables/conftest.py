import pytest

from ...fixtures import Documents, Factory


@pytest.fixture
def callable_factory(factory: Factory) -> Factory:
    return Factory(factory.api, Documents(vocabulary="v2"))
