"""Per-tenant rate limiting: at the service layer, over-limit fires raise
RateLimited (the HTTP layer maps that to 429), and each tenant has its own
bucket. Runs server-free (no HTTP), using the same guard the API calls."""

from __future__ import annotations

import pathlib
import tempfile


def run() -> None:
    from bass.api import ApiService
    from bass.errors import RateLimited
    from bass.example_run import build_agents, build_workflow
    from bass.policy import PolicyEngine, default_policies
    from bass.ratelimit import InMemoryRateLimiter
    from bass.store import SQLiteStore
    from bass.tools import _AccountingSystem, default_registry

    store = SQLiteStore(str(pathlib.Path(tempfile.mkdtemp()) / "rl.db"))
    svc = ApiService(store, build_agents(), default_registry(_AccountingSystem()),
                     PolicyEngine(default_policies()), jwt_secret="demo",
                     rate_limiter=InMemoryRateLimiter(limit=2, window_s=60.0))
    svc.register_workflow(build_workflow())

    def fire(tenant: str, n: str) -> str:
        try:
            svc.fire(tenant, "invoice-triage",
                     {"vendor": "Globex Corp", "invoice_number": n, "amount": 100})
            return "accepted (HTTP 200)"
        except RateLimited:
            return "RATE LIMITED (HTTP 429)"

    print("limit = 2 requests / window, tenant 'acme':")
    for i in range(1, 5):
        marker = "   <-- over limit" if i > 2 else ""
        print(f"  request {i} -> {fire('acme', f'RL-{i}')}{marker}")
    print(f"different tenant 'globex' (own bucket) -> {fire('globex', 'RL-X')}")
