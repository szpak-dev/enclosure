from pathlib import Path
from shutil import copyfile

import pytest
from django.test import Client

from ...support import (
    FLOW_BOUNDARIES_YAML,
    UNHEALTHY_SHAPE_YAML,
    accept_health_architecture,
    discover,
    python_project,
    registration,
)

pytestmark = [pytest.mark.django_db, pytest.mark.health]


class TestHealthArchitectureAttacks:
    @pytest.mark.django_db
    def test_health_rejects_a_project_without_an_accepted_architecture_contract(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        python_project(tmp_path)
        resolution = client.post(
            "/api/projects",
            data=registration(discover(client, tmp_path), dependencies),
            content_type="application/json",
        ).json()

        response = client.get(
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )

        assert response.status_code == 422
        assert response.json() == {"detail": "Project health requires exactly one accepted architecture contract."}

    @pytest.mark.parametrize("change", ["missing_file", "extra_file", "extra_class"])
    def test_closed_coverage_reports_file_and_class_drift(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
        change: str,
    ) -> None:
        python_project(tmp_path)
        resolution = client.post(
            "/api/projects",
            data=registration(discover(client, tmp_path), dependencies),
            content_type="application/json",
        ).json()
        accept_health_architecture(client, tmp_path, resolution, coverage="closed")
        if change == "missing_file":
            (tmp_path / "src/example/models.py").unlink()
            kind, coordinate, owners = "unverified", "src/example/models.py", []
        elif change == "extra_file":
            copyfile(
                Path(__file__).parents[4] / "fixtures/source/conformance/python/missing_class/service.py",
                tmp_path / "src/example/extra.py",
            )
            kind, coordinate, owners = "unexpected", "src/example/extra.py", []
        else:
            source = tmp_path / "src/example/service.py"
            copyfile(Path(__file__).parents[4] / "fixtures/source/conformance/python/same_file/service.py", source)
            kind, coordinate, owners = "unexpected", "src/example/service.py", ["ExampleRecord"]
        response = client.get(
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )
        assert response.status_code == 200, response.json()
        report = response.json()
        assert report["healthy"] is False
        assert report["comparison"]["conclusion"] == ("unverified" if change == "missing_file" else "does_not_conform")
        assert any(
            item["kind"] == kind and item["coordinate"]["path"] == coordinate and item["coordinate"]["owners"] == owners
            for item in report["comparison"]["findings"]
        )
        conformance = next(item for item in report["reports"] if item["id"] == "architecture-conformance")
        assert (
            conformance["failure_count"]
            == report["comparison"]["failed_count"] + report["comparison"]["unverified_count"]
        )

    @pytest.mark.django_db
    def test_health_fails_when_architecture_has_a_shape_violation(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        python_project(tmp_path)
        payload = registration(
            discover(client, tmp_path),
            dependencies,
            shape_yaml=UNHEALTHY_SHAPE_YAML,
        )
        created = client.post("/api/projects", data=payload, content_type="application/json")
        assert created.status_code == 201
        resolution = created.json()
        accept_health_architecture(client, tmp_path, resolution)

        response = client.get(
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )

        assert response.status_code == 200
        assert response.json()["healthy"] is False
        assert response.json()["failure_count"] > 0
        assert response.json()["revision"]
        assert response.json()["failure_kind"] == "failure"
        assert response.json()["advisory_kind"] == "advisory"
        finding = next(finding for finding in response.json()["failures"] if finding["rule"] == "max_classes_per_file")
        assert finding == {
            "kind": "shape",
            "rule": "max_classes_per_file",
            "target": "app.py",
            "message": "file reports 1; configured limit is 0 in realm 'project'.",
            "next_action": "Review file in app.py: max_classes_per_file is 1; configured limit is 0.",
            "source_file": "app.py",
            "realm": "project",
            "symbol_kind": "file",
            "symbol_name": "",
            "actual": 1,
            "limit": 0,
        }
        page = client.get(
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-findings",
            data={
                "kind": response.json()["failure_kind"],
                "expected_revision": response.json()["revision"],
                "offset": 0,
                "limit": 1,
            },
        )
        assert page.status_code == 200
        assert page.json()["revision"] == response.json()["revision"]
        assert page.json()["kind"] == "failure"
        assert page.json()["total"] == response.json()["failure_count"]
        assert len(page.json()["items"]) == 1

        stale = client.get(
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-findings",
            data={"kind": "failure", "expected_revision": "stale", "offset": 0, "limit": 1},
        )
        assert stale.status_code == 422
        assert stale.json() == {"detail": "Project health changed; check it again before requesting findings."}


class TestHealthArchitectureInvariants:
    @pytest.mark.django_db
    def test_health_preserves_exact_dependency_flow_location(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        (tmp_path / "uv.lock").write_text("", encoding="utf-8")
        (tmp_path / "example_tool.py").write_text(
            (Path(__file__).parents[4] / "fixtures/source/example_tool.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        source = tmp_path / "src"
        source.mkdir()
        (source / "__init__.py").write_text("", encoding="utf-8")
        module = source / "example_module"
        module.mkdir(parents=True)
        (module / "__init__.py").write_text("", encoding="utf-8")
        (module / "example_value.py").write_text(
            (Path(__file__).parents[4] / "fixtures/source/example_value.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        payload = registration(discover(client, tmp_path), dependencies)
        payload["boundaries_yaml"] = FLOW_BOUNDARIES_YAML
        resolution = client.post("/api/projects", data=payload, content_type="application/json").json()
        accept_health_architecture(client, tmp_path, resolution)

        response = client.get(
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )

        assert response.status_code == 200
        finding = next(
            finding
            for finding in response.json()["failures"]
            if finding["kind"] == "flow" and finding["target"] == "example_tool.py"
        )
        assert finding == {
            "kind": "flow",
            "rule": "boundary:unclassified",
            "target": "example_tool.py",
            "message": "tracked file does not match an architecture module",
            "next_action": (
                "Review dependency location example_tool.py at path index 0 against boundary:unclassified."
            ),
            "violation_type": "module-boundaries",
            "path": ["example_tool.py"],
            "violation_index": 0,
            "source_module": "",
            "target_module": "",
        }


class TestHealthArchitectureHappyPaths:
    @pytest.mark.django_db
    def test_health_returns_typed_conformance_evidence_for_mismatched_code(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        python_project(tmp_path)
        resolution = client.post(
            "/api/projects",
            data=registration(discover(client, tmp_path), dependencies),
            content_type="application/json",
        ).json()
        accept_health_architecture(client, tmp_path, resolution)
        (tmp_path / "src" / "example" / "service.py").write_text(
            (Path(__file__).parents[4] / "fixtures/source/service_integer_request.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )

        response = client.get(
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )

        assert response.status_code == 200, response.json()
        assert response.json()["healthy"] is False
        report = response.json()
        finding = next(item for item in report["comparison"]["findings"] if item["kind"] == "mismatched")
        difference = finding["differences"][0]
        assert difference["coordinate"]["facet"] == "parameter_type"
        assert difference["coordinate"]["member"] == {
            "kind": "ParameterCoordinate",
            "operation": "execute",
            "position": 0,
        }
        assert difference["expected"]["reference"]["declaration"]["key"] == "String"
        assert difference["observed"]["reference"]["declaration"]["key"] == "Integer"
        base = f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}"
        exact = client.get(
            base + "/architecture-health-findings",
            data={
                "expected_revision": report["revision"],
                "offset": 0,
                "limit": 1,
            },
        )
        assert exact.status_code == 200, exact.json()
        assert exact.json()["items"] == [finding]
        assert exact.json()["total"] == len(report["comparison"]["findings"])
        assert exact.json()["revision"] == report["revision"]
        for query in [
            {"expected_revision": "stale", "offset": 0, "limit": 1},
            {"expected_revision": report["revision"], "offset": -1, "limit": 1},
            {"expected_revision": report["revision"], "offset": 0, "limit": 0},
            {"expected_revision": report["revision"], "offset": 9999, "limit": 1},
        ]:
            rejected = client.get(base + "/architecture-health-findings", data=query)
            assert rejected.status_code == 422, rejected.json()

    @pytest.mark.parametrize("coverage", ["declared", "closed"])
    def test_aligned_project_reports_closed_inventory_limitations_explicitly(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
        coverage: str,
    ) -> None:
        python_project(tmp_path)
        resolution = client.post(
            "/api/projects",
            data=registration(discover(client, tmp_path), dependencies),
            content_type="application/json",
        ).json()
        accept_health_architecture(client, tmp_path, resolution, coverage=coverage)
        (tmp_path / "src/example/empty").mkdir()
        generated = tmp_path / "src/example/generated"
        generated.mkdir()
        copyfile(
            Path(__file__).parents[4] / "fixtures/source/conformance/python/missing_class/service.py",
            generated / "extra.py",
        )
        base = f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}"
        response = client.get(base + "/health-violations")
        assert response.status_code == 200, response.json()
        report = response.json()
        assert report["comparison"]["failed_count"] == 0
        if coverage == "declared":
            assert report["healthy"] is True, report
            assert report["comparison"]["conclusion"] == "conforms"
            assert report["comparison"]["findings"] == []
        else:
            assert report["healthy"] is False, report
            assert report["comparison"]["conclusion"] == "unverified"
            assert report["comparison"]["findings"]
            assert all(item["reason"] == "incomplete_inventory" for item in report["comparison"]["findings"])
        assert len(report["comparison"]["digest"]) == len(report["revision"]) == 64
        exact = client.get(
            base + "/architecture-health-findings",
            data={
                "expected_revision": report["revision"],
                "offset": 0,
                "limit": 10,
            },
        )
        assert exact.status_code == 200, exact.json()
        assert exact.json() == {
            "revision": report["revision"],
            "offset": 0,
            "limit": 10,
            "total": len(report["comparison"]["findings"]),
            "items": report["comparison"]["findings"],
            "has_more": False,
            "next_offset": len(report["comparison"]["findings"]),
        }
