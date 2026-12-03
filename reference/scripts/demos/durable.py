"""Durable end-to-end run: the invoice-triage pipeline on SQLite, with the full
event log read back from the store."""

from __future__ import annotations


def run() -> None:
    from bass.example_run import main
    main()
