"""Crash-recovery: a process dies after a side effect but before the final
checkpoint; on restart the run resumes and the side effect is NOT repeated."""

from __future__ import annotations

import pathlib
import tempfile


def run() -> None:
    from bass.agent import AgentRuntime
    from bass.example_run import build_agents, build_workflow
    from bass.models import Run
    from bass.policy import PolicyEngine, default_policies
    from bass.store import SQLiteStore
    from bass.tools import MockModel, _AccountingSystem, default_registry
    from bass.workflow import WorkflowEngine

    store = SQLiteStore(str(pathlib.Path(tempfile.mkdtemp()) / "chaos.db"))
    store.ensure_tenant("acme", "Acme", {})
    acct = _AccountingSystem()
    tools = default_registry(acct)
    wf = build_workflow()

    def engine() -> WorkflowEngine:
        pol = PolicyEngine(default_policies())
        rt = AgentRuntime(MockModel(), tools, pol)
        e = WorkflowEngine(store, build_agents(), tools, pol, rt, approval_fn=lambda *a, **k: True)
        rt._emit = e.emit
        return e

    run_obj = Run(tenant_id="acme", workflow_id=wf.id, workflow_version=wf.version,
                  trigger_event={"amount": 8200.0, "vendor": "Globex Corp",
                                 "invoice_number": "CRASH-1"},
                  idempotency_key="crash", cursor_step=wf.start)
    run_obj, _ = store.create_or_get_run(run_obj)

    # The final checkpoint fails once, AFTER the AP entry posted + effect recorded.
    real = store.checkpoint
    state = {"boom": False}

    def crashing(r, events):
        if r.cursor_step is None and not state["boom"]:
            state["boom"] = True
            raise RuntimeError("** simulated process crash before final checkpoint **")
        return real(r, events)

    store.checkpoint = crashing
    try:
        engine().resume(run_obj, wf)
    except RuntimeError as exc:
        print("CRASH:", exc)
    print(f"after crash:  AP entries posted = {acct.count()}  (side effect already happened)")

    store.checkpoint = real
    reloaded = store.load_run("acme", run_obj.id)
    print(f"durable cursor survived at step = {reloaded.cursor_step!r}, status = {reloaded.status.value}")
    final = engine().resume(reloaded, wf)
    print(f"after resume: status = {final.status.value}, AP entries posted = {acct.count()}"
          "   <-- EXACTLY ONCE across the crash")
    types = [e.type for e in store.list_events("acme", run_obj.id)]
    print("replayed (not re-executed)?", "tool_result_replayed" in types)
