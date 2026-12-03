"""Cron triggers: the 5-field matcher, and the scheduler firing once per matched
minute (deterministic key dedups repeat ticks / multiple replicas)."""

from __future__ import annotations

from datetime import datetime


def run() -> None:
    from bass.schedule import Schedule, Scheduler, cron_matches

    print("cron matcher:")
    for expr, dt, label in [
        ("*/15 * * * *", datetime(2026, 12, 3, 9, 30), "every 15 min @ 09:30"),
        ("*/15 * * * *", datetime(2026, 12, 3, 9, 37), "every 15 min @ 09:37"),
        ("0 9 * * 1-5", datetime(2026, 12, 3, 9, 0), "9am weekdays @ Thu 09:00"),
        ("0 9 * * 1-5", datetime(2026, 12, 5, 9, 0), "9am weekdays @ Sat 09:00"),
    ]:
        print(f"  {expr:14} {label:28} -> {cron_matches(expr, dt)}")

    print("\nscheduler firing + once-per-minute dedup:")
    sched = Schedule(tenant_id="acme", workflow_name="invoice-triage", cron="*/15 * * * *")
    seen: dict[str, str] = {}

    def fire(s: Schedule, trigger: dict) -> str:
        key = trigger["message_id"]
        new = key not in seen
        if new:
            seen[key] = trigger["fired_for"]
        print(f"    slot={trigger['fired_for']} key=…{key[-16:]} -> "
              f"{'NEW run' if new else 'dedup (no new run)'}")
        return seen[key]

    scheduler = Scheduler([sched])
    print("  tick 09:30 (matches):")
    scheduler.tick(datetime(2026, 12, 3, 9, 30), fire)
    print("  tick 09:30 AGAIN (same minute / 2nd replica):")
    scheduler.tick(datetime(2026, 12, 3, 9, 30), fire)
    print("  tick 09:31 (no match):")
    fired = scheduler.tick(datetime(2026, 12, 3, 9, 31), fire)
    print(f"    fired {len(fired)} runs")
    print(f"\n  total distinct runs = {len(seen)}  (one per matched minute, not per tick)")
