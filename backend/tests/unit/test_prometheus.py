"""Unit test for the prometheus module."""

import httpx
import pytest
from hamcrest import assert_that, equal_to

from taramonit.prometheus import Prometheus, PrometheusError


def prometheus_with(handler):
    """Prometheus whose requests are answered by `handler`."""
    client = httpx.AsyncClient(base_url="http://localhost", transport=httpx.MockTransport(handler))
    return Prometheus(client)


def respond(status_code=200, **json):
    """Handler answering every request with `json`."""
    return lambda request: httpx.Response(status_code, json=json)


def raise_error(error):
    """Handler failing every request with `error`."""
    def handler(request):
        raise error
    return handler


@pytest.mark.asyncio
@pytest.mark.parametrize("data, expected", [
    ({"result": [{"value": [2.0, "1"]}]}, 1.0),
    ({"result": []}, None),
])
async def test_prometheus_query_result(data, expected):
    """Querying Prometheus should return the first value, or None for an empty result."""
    prometheus = prometheus_with(respond(status="success", data=data))

    result = await prometheus.query("test")

    assert_that(result, equal_to(expected))


@pytest.mark.asyncio
@pytest.mark.parametrize("handler", [
    pytest.param(respond(400, status="error"), id="error status code"),
    pytest.param(respond(status="error", data={"result": []}), id="error status"),
    pytest.param(lambda request: httpx.Response(200, text="not json"), id="not json"),
    pytest.param(respond(status="success", data={}), id="unexpected shape"),
    pytest.param(raise_error(httpx.ConnectError("refused")), id="connect error"),
    pytest.param(raise_error(httpx.ReadTimeout("timeout")), id="timeout"),
])
async def test_prometheus_query_failure(handler):
    """Querying Prometheus should raise PrometheusError when it fails or answers unexpectedly."""
    prometheus = prometheus_with(handler)

    with pytest.raises(PrometheusError):
        await prometheus.query("test")
