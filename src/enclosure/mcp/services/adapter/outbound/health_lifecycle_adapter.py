import asyncio
from dataclasses import dataclass

from wireup import injectable

from .....projects.services.adapter.inbound.health_workers_adapter import HealthWorkersAdapter


@injectable
@dataclass(frozen=True)
class HealthLifecycleAdapter:
    workers: HealthWorkersAdapter

    async def start(self, run_id: str) -> None:
        await asyncio.to_thread(self.workers.start, run_id)

    async def close(self) -> None:
        await asyncio.to_thread(self.workers.close)
