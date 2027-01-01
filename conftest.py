"""Pytest setup: makes the project root importable and keeps tests offline and deterministic."""
import os

os.environ.setdefault("SUBWISE_RATES_OFFLINE", "1")   # static reference rates, no network in unit tests
