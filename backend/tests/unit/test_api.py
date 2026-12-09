"""Unit tests for the api module."""

import httpx
from hamcrest import (
    assert_that,
    has_entries,
    has_item,
    has_items,
    only_contains,
)

from taramonit.api import (
    app,
    get_prometheus,
)
from taramonit.prometheus import Prometheus


def use_prometheus(handler, prometheus_url):
    """Answer the app's Prometheus queries with `handler`."""
    client = httpx.AsyncClient(base_url=prometheus_url, transport=httpx.MockTransport(handler))
    app.dependency_overrides[get_prometheus] = lambda: Prometheus(client)


def result(value):
    """Prometheus response with one `value`, or an empty result for None."""
    data = {"result": [] if value is None else [{"value": [None, value]}]}
    return httpx.Response(200, json={"status": "success", "data": data})


def test_api_status(api_app):
    """The status endpoint should return the overall status."""
    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(
        status="operational",
        services=only_contains(has_entries(status="up")),
    ))


def test_api_status_missing_series(api_app, prometheus_url):
    """A service whose series is missing should be down, the rest unaffected."""
    use_prometheus(
        lambda request: result(None if "id.taram.ca" in request.url.params["query"] else 1.0),
        prometheus_url,
    )

    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(
        status="degraded",
        services=has_items(
            has_entries(name="ID", status="down", availability_24h=None),
            has_entries(name="Wiki", status="up", availability_24h=1.0),
        ),
    ))


def test_api_status_prometheus_failure(api_app, prometheus_url):
    """A service that Prometheus fails to answer for should be unknown, the rest unaffected."""
    use_prometheus(
        lambda request: httpx.Response(500) if "id.taram.ca" in request.url.params["query"] else result(1.0),
        prometheus_url,
    )

    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(
        status="unknown",
        services=has_items(
            has_entries(name="ID", status="unknown", availability_24h=None),
            has_entries(name="Wiki", status="up", availability_24h=1.0),
        ),
    ))


def test_api_status_availability_failure(api_app, prometheus_url):
    """A service whose availability Prometheus fails to answer for should be unknown."""
    use_prometheus(
        lambda request: httpx.Response(500) if "avg_over_time" in request.url.params["query"] else result(1.0),
        prometheus_url,
    )

    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(
        services=only_contains(has_entries(status="unknown")),
    ))


def test_api_status_prometheus_down(api_app, prometheus_url):
    """The status should be unknown, not an error, when Prometheus can't be reached."""
    def handler(request):
        raise httpx.ConnectError("refused")

    use_prometheus(handler, prometheus_url)

    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(
        status="unknown",
        services=only_contains(has_entries(status="unknown")),
    ))


def test_api_status_down_and_unknown(api_app, prometheus_url):
    """The status should be degraded when a service is down, even if others are unknown."""
    def handler(request):
        query = request.url.params["query"]
        if "id.taram.ca" in query:
            return httpx.Response(500)
        return result(None if "wiki.taram.ca" in query else 1.0)

    use_prometheus(handler, prometheus_url)

    response = api_app.get("/api/status")

    assert_that(response.json(), has_entries(status="degraded"))


def test_api_status_availability_query(api_app, prometheus_url):
    """The availability query should fill the steps where the service has no series with 0."""
    queries = []

    def handler(request):
        queries.append(request.url.params["query"])
        return result(1.0)

    use_prometheus(handler, prometheus_url)

    api_app.get("/api/status")

    assert_that(queries, has_item(
        'avg_over_time((max(probe_success{instance="https://wiki.taram.ca"}) or vector(0))[24h:]) * 100'
    ))
