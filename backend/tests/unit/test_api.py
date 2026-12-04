"""Unit tests for the api module."""

import httpx
from hamcrest import (
    assert_that,
    has_entries,
    has_items,
    only_contains,
)

from taramonit.api import (
    app,
    get_prometheus,
)
from taramonit.prometheus import Prometheus


def test_api_status(api_app):
    """The status endpoint should return the overall status."""
    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(
        status="operational",
        services=only_contains(has_entries(status="up")),
    ))


def test_api_status_missing_series(api_app, prometheus_url):
    """A service whose series is missing should be down, the rest unaffected."""
    def handler(request):
        empty = "id.taram.ca" in request.url.params["query"]
        return httpx.Response(200, json={
            "status": "success",
            "data": {"result": [] if empty else [{"value": [None, 1.0]}]},
        })

    client = httpx.AsyncClient(base_url=prometheus_url, transport=httpx.MockTransport(handler))
    app.dependency_overrides[get_prometheus] = lambda: Prometheus(client)

    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(
        status="degraded",
        services=has_items(
            has_entries(name="ID", status="down", availability_24h=None),
            has_entries(name="Wiki", status="up", availability_24h=1.0),
        ),
    ))
