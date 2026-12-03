"""Three fail-safe guarantees: the connector circuit breaker, the budget ceiling
failing a run closed, and the fail-closed policy engine."""

from __future__ import annotations

import pathlib
import tempfile


def _circuit_breaker() -> None:
    from bass.connectors import Connector, ReliabilityConfig, Transient
    from bass.errors import CircuitOpen, ConnectorError

    print("1. Connector circuit breaker (opens after 3 failures):")
    cfg = ReliabilityConfig(timeout_s=1.0, max_retries=0, breaker_threshold=3, breaker_reset_s=30)
    conn = Connector("payments-api", cfg, sleep=lambda _: None)

    def always_down(args):
        raise Transient("upstream 503")

    for i in range(1, 6):
        try:
            conn.run(always_down, {})
            print(f"  call {i}: ok")
        except CircuitOpen as exc:
            print(f"  call {i}: CIRCUIT OPEN — not attempted  ({exc})")
        except ConnectorError:
            print(f"  call {i}: attempt failed (Transient) — breaker counting")


def _budget() -> None:
    from bass.agent import AgentRuntime
    from bass.errors import BudgetExceeded
    from bass.example_run import build_agents, build_workflow
    from bass.models import Run
    from bass.policy import PolicyEngine, default_policies
    from bass.store import SQLiteStore
    from bass.tools import MockModel, _AccountingSystem, default_registry
    from bass.workflow import WorkflowEngine

    print("\n2. Budget ceiling fails the run closed:")
    store = SQLiteStore(str(pathlib.Path(tempfile.mkdtemp()) / "bud.db"))
    store.ensure_tenant("acme", "Acme", {})
    acct = _AccountingSystem()
    tools = default_registry(acct)
    tight = build_workflow()
    tight.budget_usd = 0.001                       # the extract step alone costs $0.002
    pol = PolicyEngine(default_policies())
    rt = AgentRuntime(MockModel(), tools, pol)
    eng = WorkflowEngine(store, build_agents(), tools, pol, rt, approval_fn=lambda *a, **k: True)
    rt._emit = eng.emit
    run_obj = Run(tenant_id="acme", workflow_id=tight.id, workflow_version=tight.version,
                  trigger_event={"amount": 100.0, "vendor": "Globex Corp",
                                 "invoice_number": "BUD-1"},
                  idempotency_key="bud", cursor_step=tight.start)
    run_obj, _ = store.create_or_get_run(run_obj)
    try:
        eng.resume(run_obj, tight)
    except BudgetExceeded as exc:
        print(f"  BudgetExceeded: {exc}")
    reloaded = store.load_run("acme", run_obj.id)
    print(f"  run status = {reloaded.status.value}   AP entries posted = {acct.count()}"
          "  (failed closed, nothing posted)")


def _policy() -> None:
    from bass.models import Agent, Tool
    from bass.policy import PolicyEngine, default_policies

    print("\n3. Policy engine (deny-by-default / fail-closed):")
    eng = PolicyEngine(default_policies())

    def tool(name: str, side: bool) -> Tool:
        return Tool(name=name, description="", connector="c", fn=lambda a: None, side_effect=side)

    cases = [
        (Agent(name="a", role="", instructions="", tools=[]),
         tool("delete_database", True), {}, "unlisted tool (not in allow-list)"),
        (Agent(name="a", role="", instructions="", tools=["writer"]),
         tool("writer", True), {}, "mutating tool, no explicit allow rule"),
        (Agent(name="a", role="", instructions="", tools=["lookup"]),
         tool("lookup", False), {}, "read-only tool, allow-listed"),
        (Agent(name="a", role="", instructions="", tools=["create_ap_entry"]),
         tool("create_ap_entry", True), {"amount": 9000}, "AP entry $9,000 (over threshold)"),
    ]
    for agent, t, args, label in cases:
        decision = eng.check(agent, t, args, {})
        print(f"  {label:42} -> {decision.effect.value.upper()}")


def run() -> None:
    _circuit_breaker()
    _budget()
    _policy()
