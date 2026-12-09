"""Testing fixtures."""

import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from taramonit.api import (
    app,
    get_prometheus,
)
from taramonit.testing.prometheus import query_result, stub_prometheus


@pytest.fixture
def api_app(prometheus, prometheus_url):
    """API testing app."""
    app.dependency_overrides[get_prometheus] = lambda: prometheus

    env = {
        "PROMETHEUS_URL": prometheus_url,
    }

    try:
        with patch.dict(os.environ, env), TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def prometheus_url():
    return "http://localhost"


@pytest.fixture
def prometheus():
    """Prometheus fixture with success results."""
    return stub_prometheus(lambda request: query_result(1.0))
