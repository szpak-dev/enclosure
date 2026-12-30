import os
from dataclasses import dataclass
from multiprocessing.connection import Connection

from django import setup
from django.db import connections
from modwire_hex.django import DjangoRequest


@dataclass(frozen=True)
class HealthWorkerProcess:
    connection: Connection

    def run(self) -> None:
        os.setsid()
        setup()

        from ..evaluation import HealthWorkerEvaluationService
        from ..model import HealthWorkerReady
        from .session import HealthWorkerSession

        connections.close_all()
        try:
            with DjangoRequest.enter_scope() as scope:
                evaluation = scope.get(HealthWorkerEvaluationService)
                self.connection.send(HealthWorkerReady().model_dump(mode="json"))
                HealthWorkerSession(connection=self.connection, evaluation=evaluation).run()
        finally:
            self.connection.close()
            connections.close_all()
