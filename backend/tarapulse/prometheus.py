import httpx
from attrs import define
from httpx import AsyncClient


class PrometheusError(Exception):
    """Raised when Prometheus fails or answers a query unexpectedly."""


@define(frozen=True)
class Prometheus:

    http_client: AsyncClient

    async def query(self, query: str) -> float | None:
        """Query Prometheus and return the first result value, or None for an empty result.

        :raises PrometheusError: when Prometheus fails or answers unexpectedly.
        """
        try:
            response = await self.http_client.get(
                "/api/v1/query",
                params={"query": query}
            )
            response.raise_for_status()
            data = response.json()
            status = data["status"]
            result = data["data"]["result"]
            value = float(result[0]["value"][1]) if result else None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
            raise PrometheusError(f"{e!r} for query: {query}") from e

        if status != "success":
            raise PrometheusError(f"Unexpected status {status!r} for query: {query}")

        return value
