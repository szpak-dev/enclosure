from dataclasses import dataclass

from wireup import injectable

from ...health.execution.adapters.registry import HealthWorkerRegistry


@injectable
@dataclass(frozen=True)
class HealthWorkersAdapter:
    workers: HealthWorkerRegistry

    def start(self, run_id: str) -> None:
        self.workers.start(run_id)

    def close(self) -> None:
        self.workers.close()
