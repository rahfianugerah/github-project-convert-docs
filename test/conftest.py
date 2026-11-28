"""Shared fixtures: settings isolated from the real environment, and no network."""

import socket

import pytest

from app.settings import Settings


@pytest.fixture
def env(monkeypatch, tmp_path):
    """No GITHUB_TOKEN, and a .env path in tmp_path, so no real token or .env is ever read."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    env_file = tmp_path / ".env"
    monkeypatch.setitem(Settings.model_config, "env_file", env_file)
    return env_file


@pytest.fixture
def no_network(monkeypatch):
    """Fail the test on any outgoing connection."""

    def refuse(*args, **kwargs):
        raise AssertionError("a network connection was attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
