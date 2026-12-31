import os
from collections.abc import Callable, Iterator
from uuid import uuid4

import pytest
from django.conf import settings
from django.db import connections
from django.http import HttpResponse
from django.http.response import HttpResponseBase
from django.test import Client

from .guidance_reviews import example_reviewer
from .http_fixture import BackgroundClient


@pytest.fixture(scope="session")
def django_db_modify_db_settings() -> None:
    connections["default"].settings_dict["TEST"]["NAME"] = uuid4().hex


@pytest.fixture
def background_get() -> Callable[[str], HttpResponse]:
    return BackgroundClient().get


@pytest.fixture(scope="session", autouse=True)
def isolate_project_health_cache(tmp_path_factory: pytest.TempPathFactory):
    cache_directory = tmp_path_factory.getbasetemp() / "health-cache"
    previous_environment = os.environ.get("PROJECT_HEALTH_CACHE_DIRECTORY")
    previous_setting = settings.PROJECT_HEALTH_CACHE_DIRECTORY
    settings.PROJECT_HEALTH_CACHE_DIRECTORY = str(cache_directory)
    os.environ["PROJECT_HEALTH_CACHE_DIRECTORY"] = str(cache_directory)
    try:
        yield
    finally:
        settings.PROJECT_HEALTH_CACHE_DIRECTORY = previous_setting
        if previous_environment is None:
            del os.environ["PROJECT_HEALTH_CACHE_DIRECTORY"]
        else:
            os.environ["PROJECT_HEALTH_CACHE_DIRECTORY"] = previous_environment


@pytest.fixture(scope="session", autouse=True)
def isolate_modwire_cache(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    cache_directory = tmp_path_factory.getbasetemp() / "modwire-cache"
    previous_environment = os.environ.get("MODWIRE_CACHE_DIRECTORY")
    previous_setting = settings.MODWIRE_CACHE_DIRECTORY
    settings.MODWIRE_CACHE_DIRECTORY = str(cache_directory)
    os.environ["MODWIRE_CACHE_DIRECTORY"] = str(cache_directory)
    try:
        yield
    finally:
        settings.MODWIRE_CACHE_DIRECTORY = previous_setting
        if previous_environment is None:
            del os.environ["MODWIRE_CACHE_DIRECTORY"]
        else:
            os.environ["MODWIRE_CACHE_DIRECTORY"] = previous_environment


@pytest.fixture
def reviewer_client(db: None) -> Client:
    return example_reviewer()


@pytest.fixture
def approve_operation(admin_client: Client) -> Callable[[Client, HttpResponseBase], None]:
    def approve(client: Client, response: HttpResponseBase) -> None:
        assert response.status_code == 409
        payload = response.json()
        approval_request_id = payload.get("approval_request_id") or payload["properties"]["approval_request_id"]
        approved = admin_client.post(f"/api/security/approval-requests/{approval_request_id}/approvals")
        assert approved.status_code == 200
        approved_payload = approved.json()
        assert (approved_payload.get("state") or approved_payload["properties"]["state"]) == "approved"

    return approve
