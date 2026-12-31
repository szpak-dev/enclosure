from dataclasses import dataclass, field
from http import HTTPStatus

import httpx2
from django.test import Client
from pydantic import JsonValue

from tests.guidance_reviews import approve_guidance, example_reviewer

from ..server_fixture import Database


@dataclass(frozen=True)
class Api:
    client: Client
    reviewer: Client = field(default_factory=example_reviewer)

    def approve(self, receipt: str) -> None:
        approve_guidance(self.reviewer, receipt)

    def post(
        self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.CREATED
    ) -> dict[str, JsonValue]:
        response = self.client.post(url, data=body, content_type="application/json")
        assert response.status_code == status, response.content.decode()
        return response.json()

    def put(self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.put(url, data=body, content_type="application/json")
        assert response.status_code == status, response.content.decode()
        return response.json()

    def get(self, url: str, status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.get(url)
        assert response.status_code == status, response.content.decode()
        return response.json()


@dataclass(frozen=True)
class RemoteApi:
    client: httpx2.Client

    def approve(self, receipt: str) -> None:
        with httpx2.Client(base_url=self.client.base_url, timeout=30) as reviewer:
            login = "/admin/login/"
            form = reviewer.get(login)
            form.raise_for_status()
            response = reviewer.post(
                login,
                data={
                    "username": "example-reviewer",
                    "password": Database.reviewer_password,
                    "csrfmiddlewaretoken": form.cookies["csrftoken"],
                },
            )
            assert response.status_code == HTTPStatus.FOUND
            path = f"/api/security/approval-requests/guidance-reviews/{receipt}"
            review = reviewer.get(path)
            review.raise_for_status()
            approved = reviewer.post(
                path + "/approve",
                json={"scope_digest": review.json()["scope_digest"]},
                headers={"X-CSRFToken": reviewer.cookies["csrftoken"]},
            )
            approved.raise_for_status()

    def post(
        self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.CREATED
    ) -> dict[str, JsonValue]:
        response = self.client.post(url, json=body)
        assert response.status_code == status, response.text
        return response.json()

    def put(self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.put(url, json=body)
        assert response.status_code == status, response.text
        return response.json()

    def get(self, url: str, status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.get(url)
        assert response.status_code == status, response.text
        return response.json()
