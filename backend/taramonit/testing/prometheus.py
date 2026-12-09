"""Testing helpers for Prometheus."""

import httpx

from taramonit.prometheus import Prometheus


def stub_prometheus(handler) -> Prometheus:
    """Prometheus whose queries `handler` answers."""
    client = httpx.AsyncClient(base_url="http://prometheus", transport=httpx.MockTransport(handler))
    return Prometheus(client)


def query_result(value) -> httpx.Response:
    """Prometheus response with one `value`, or an empty result for None."""
    data = {"result": [] if value is None else [{"value": [None, value]}]}
    return httpx.Response(200, json={"status": "success", "data": data})
