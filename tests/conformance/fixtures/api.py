from dataclasses import dataclass
from http import HTTPStatus

import httpx2
from django.test import Client
from pydantic import JsonValue


@dataclass(frozen=True)
class Api:
    client: Client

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
