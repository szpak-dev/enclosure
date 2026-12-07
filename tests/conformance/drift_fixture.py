from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile
from threading import Event


@dataclass(frozen=True)
class GrowingSource:
    source: Path
    directory: Path

    def grow(self, started: Event, stopped: Event) -> tuple[Path, ...]:
        paths = []
        while not stopped.is_set():
            target = self.directory / f"example-drift-{len(paths)}.py"
            copyfile(self.source, target)
            paths.append(target)
            started.set()
            stopped.wait(0.01)
        return tuple(paths)

    @contextmanager
    def active(self) -> Iterator[None]:
        started = Event()
        stopped = Event()
        with ThreadPoolExecutor(max_workers=1) as executor:
            growing = executor.submit(self.grow, started, stopped)
            try:
                assert started.wait(timeout=5)
                yield
            finally:
                stopped.set()
                for path in growing.result(timeout=5):
                    path.unlink()
