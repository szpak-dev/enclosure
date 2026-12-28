import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from errno import ENXIO
from http import HTTPMethod
from pathlib import Path
from threading import Barrier
from time import monotonic, sleep

import pytest
from django.db import connections
from django.http import HttpResponse
from django.test import Client
from pydantic import JsonValue


@dataclass(frozen=True)
class BlockedSource:
    path: Path

    def wait_for_reader(self) -> int:
        deadline = monotonic() + 10
        while monotonic() < deadline:
            try:
                return os.open(self.path, os.O_WRONLY | os.O_NONBLOCK)
            except OSError as error:
                if error.errno != ENXIO:
                    raise
                sleep(0.01)
        pytest.fail("The health request did not reach the blocking source fixture.")


def concurrent_posts(
    url: str, bodies: tuple[dict[str, JsonValue], ...], method: HTTPMethod = HTTPMethod.POST
) -> tuple[HttpResponse, ...]:
    return concurrent_requests(tuple(HttpWrite(url, body, method) for body in bodies))


@dataclass(frozen=True)
class HttpWrite:
    url: str
    body: dict[str, JsonValue]
    method: HTTPMethod = HTTPMethod.POST


def concurrent_requests(requests: tuple[HttpWrite, ...]) -> tuple[HttpResponse, ...]:
    start = Barrier(len(requests))

    def send(request: HttpWrite) -> HttpResponse:
        start.wait(timeout=10)
        try:
            return Client().generic(
                request.method, request.url, data=json.dumps(request.body), content_type="application/json"
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(requests)) as executor:
        return tuple(executor.map(send, requests))
