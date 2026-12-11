from django.db import connections
from django.http import HttpResponse
from django.test import Client


class BackgroundClient:
    def get(self, path: str) -> HttpResponse:
        try:
            return Client().get(path)
        finally:
            connections.close_all()
