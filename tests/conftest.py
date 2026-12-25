"""Shared fixtures."""

import pytest

import custom_components  # noqa: F401  Load ours before the plugin's own copy.


@pytest.fixture(scope="session", autouse=True)
def mock_bluetooth_adapters():
    """Skip the test plugin's Bluetooth setup, which this integration never uses."""
    yield


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load custom_components."""
    yield
