from collections import Counter, defaultdict
from dataclasses import dataclass, field
from os import environ, replace
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile
from typing import Annotated

import pytest
from pydantic import Field, RootModel
from xdist import is_xdist_worker


class FileTimes(RootModel[dict[str, Annotated[float, Field(ge=0, allow_inf_nan=False)]]]):
    pass


@dataclass(eq=False)
class FileSchedule:
    history: FileTimes
    output: Path
    shard: int
    shards: int
    elapsed: Counter[str] = field(default_factory=Counter)

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, config: pytest.Config, items: list[pytest.Item]) -> None:
        files: dict[str, list[pytest.Item]] = defaultdict(list)
        for item in items:
            files[item.nodeid.partition("::")[0]].append(item)

        history = self.history.root
        samples = [history[path] / len(tests) for path, tests in files.items() if path in history]
        typical = median(samples) if samples else 1.0
        weights = {path: history.get(path, typical * len(tests)) for path, tests in files.items()}
        totals = [0.0] * self.shards
        selected: list[pytest.Item] = []
        deselected: list[pytest.Item] = []
        for path in sorted(files, key=lambda path: (-weights[path], path)):
            destination = totals.index(min(totals))
            totals[destination] += weights[path]
            (selected if destination == self.shard - 1 else deselected).extend(files[path])
        items[:] = selected
        config.hook.pytest_deselected(items=deselected)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        self.elapsed[report.nodeid.partition("::")[0]] += report.duration

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        if is_xdist_worker(session) or session.config.option.collectonly:
            return
        if self.shards > 1 and exitstatus == pytest.ExitCode.NO_TESTS_COLLECTED:
            session.exitstatus = pytest.ExitCode.OK
        elif exitstatus != pytest.ExitCode.OK or not self.elapsed:
            return
        self.output.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.output.parent, delete=False) as pending:
            pending.write(FileTimes(dict(self.elapsed)).model_dump_json().encode())
        replace(pending.name, self.output)


def pytest_configure(config: pytest.Config) -> None:
    history = Path(environ["PYTEST_FILE_HISTORY"])
    shard = int(environ.get("PYTEST_FILE_SHARD", "1"))
    shards = int(environ.get("PYTEST_FILE_SHARDS", "1"))
    if not 1 <= shard <= shards:
        raise pytest.UsageError("PYTEST_FILE_SHARD must be between 1 and PYTEST_FILE_SHARDS")
    output = history.with_stem(f"{history.stem}-{shard}") if shards > 1 else history
    config.pluginmanager.register(
        FileSchedule(
            FileTimes.model_validate_json(history.read_bytes()) if history.exists() else FileTimes({}),
            Path(environ.get("PYTEST_FILE_RESULT", str(output))),
            shard,
            shards,
        )
    )
