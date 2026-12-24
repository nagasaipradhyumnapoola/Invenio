"""Workflow runs and workspaces must outlive the process that created them."""

import asyncio
import json

import httpx

from app.workflow import engine as engine_module
from app.workflow.models import WorkflowRun
from app.workflow.nodes import BaseNode
from app.workflow.service import WorkflowService
from app.workspace.service import WorkspaceService


class _FakeNode(BaseNode):
    def __init__(self):
        super().__init__("node_fake", "Fake", "planner")

    async def execute(self, state):
        from app.cross_domain.models import DomainSignature

        return (
            {
                "domain_a": "x", "domain_b": "y", "intersection_count": None, "white_space_novelty": None,
                "maturity_stage": "unverified", "domain_a_signature": DomainSignature(domain="x"),
                "domain_b_signature": DomainSignature(domain="y"), "summary": {"ok": True},
            },
            0.9,
            "done",
        )


def _use_fake_nodes(monkeypatch):
    for name in ("DomainScoutNode", "ResearchSearchNode", "AnalogyCorrelationNode", "EvidenceNode", "HypothesisNode", "ReportNode"):
        monkeypatch.setattr(engine_module, name, _FakeNode)


def _store(tmp_path):
    from app.core.store import SQLiteStore

    return SQLiteStore(tmp_path / "runs.db")


async def _finish(service, run_id):
    for _ in range(200):
        run = await service.get_run(run_id)
        if run.status in ("completed", "failed"):
            return run
        await asyncio.sleep(0.01)
    raise AssertionError("run never finished")


def test_completed_run_survives_a_restart(tmp_path, monkeypatch):
    _use_fake_nodes(monkeypatch)

    async def _go():
        first = WorkflowService(_store(tmp_path))
        run_id = await first.start_workflow("x + y")
        await _finish(first, run_id)
        return await WorkflowService(_store(tmp_path)).get_run(run_id)

    run = asyncio.run(_go())
    assert run.status == "completed"
    assert run.summary == {"ok": True}


def test_workspace_is_built_and_reloaded_after_restarts(tmp_path, monkeypatch):
    _use_fake_nodes(monkeypatch)

    async def _go():
        first = WorkflowService(_store(tmp_path))
        run_id = await first.start_workflow("x + y")
        await _finish(first, run_id)
        store = _store(tmp_path)
        workspace_id = await WorkspaceService(store, WorkflowService(store)).generate_from_run(run_id)
        fresh = _store(tmp_path)
        return await WorkspaceService(fresh, WorkflowService(fresh)).get_workspace(workspace_id)

    workspace = asyncio.run(_go())
    assert workspace.query == "x + y"
    assert "unverified" in workspace.sections[0].content


def test_run_interrupted_by_a_restart_is_reported_failed(tmp_path):
    async def _go():
        store = _store(tmp_path)
        run = WorkflowRun(id="r1", query="q", status="running")
        await store.set("run:r1", json.dumps({"saved_at": 0, "run": run.model_dump(mode="json")}), 3600)
        return await WorkflowService(store).get_run("r1")

    run = asyncio.run(_go())
    assert run.status == "failed"
    assert "interrupted" in run.logs[-1].message.lower()


def test_serverless_run_finishes_before_responding(tmp_path, monkeypatch):
    _use_fake_nodes(monkeypatch)
    monkeypatch.setenv("VERCEL", "1")

    async def _go():
        service = WorkflowService(_store(tmp_path))
        return await service.get_run(await service.start_workflow("x + y"))

    assert asyncio.run(_go()).status == "completed"


def test_sqlite_store_expires_old_records(tmp_path):
    async def _go():
        store = _store(tmp_path)
        await store.set("gone", "1", -1)
        await store.set("kept", "2", 60)
        return await store.get("gone"), await store.get("kept")

    assert asyncio.run(_go()) == (None, "2")


def test_redis_store_round_trip_over_rest():
    from app.core.store import RedisRestStore

    data = {}

    def _server(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer tok"
        command = json.loads(request.content)
        if command[0] == "SET":
            assert command[3:] == ["EX", 60]
            data[command[1]] = command[2]
            return httpx.Response(200, json={"result": "OK"})
        return httpx.Response(200, json={"result": data.get(command[1])})

    async def _go():
        store = RedisRestStore("https://kv.test", "tok", transport=httpx.MockTransport(_server))
        await store.set("k", "v", 60)
        return await store.get("k"), await store.get("missing")

    assert asyncio.run(_go()) == ("v", None)


def test_workspace_is_refused_for_an_unfinished_run(tmp_path):
    import pytest

    async def _go():
        store = _store(tmp_path)
        run = WorkflowRun(id="r2", query="q", status="running")
        await store.set("run:r2", json.dumps({"saved_at": 9e12, "run": run.model_dump(mode="json")}), 3600)
        await WorkspaceService(store, WorkflowService(store)).generate_from_run("r2")

    with pytest.raises(ValueError, match="not completed"):
        asyncio.run(_go())
