import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import httpx
from fastapi import (
    Depends,
    FastAPI,
    Request,
    Response,
)
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import REGISTRY
from prometheus_client.openmetrics.exposition import (
    CONTENT_TYPE_LATEST,
    generate_latest,
)
from pydantic import BaseModel

from taramonit.prometheus import Prometheus, PrometheusError
from taramonit.telemetry import (
    TelemetryMiddleware,
    setup_telemetry,
)

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.http_client = httpx.AsyncClient(
        base_url=os.environ["PROMETHEUS_URL"],
        timeout=httpx.Timeout(10.0),
        limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        # http2=True,  # optional
    )
    try:
        yield
    finally:
        await app.state.http_client.aclose()

app = FastAPI(
    lifespan=lifespan,
    docs_url="/api/swagger",
    openapi_url="/api/openapi.json",
)

# Allow CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TelemetryMiddleware,
    app_name="api",
)

setup_telemetry(app, "api", "tempo:4317")

class ServiceStatus(BaseModel):
    name: str
    status: Literal["up", "down", "unknown"]
    availability_24h: float | None = None


class OverallStatus(BaseModel):
    status: Literal["operational", "degraded", "unknown"]
    services: list[ServiceStatus]


def get_prometheus(request: Request):
    http_client = request.app.state.http_client
    return Prometheus(http_client)

PrometheusDep = Annotated[Prometheus, Depends(get_prometheus)]


# Each service's query is 1 when up. Listed rather than discovered, so a service
# whose series vanish shows as down instead of disappearing from the page.
SERVICES = {
    "Chat": 'probe_success{cluster="chat", instance="http://tarachat-backend/health"}',
    "Dovecot": 'clamp_max(count(dovecot_build_info), 1)',
    "ID": 'probe_success{instance="https://id.taram.ca"}',
    "Lists": 'probe_success{instance="https://lists.taram.ca"}',
    "Mail (incoming)": 'probe_success{instance="mx.taram.ca:25"}',
    "Mail (outgoing)": 'min(probe_success{job="blackbox-smtp-postfix"})',
    "Mail (web)": 'probe_success{instance="https://mail.taram.ca"}',
    "Meteo": 'probe_success{instance="https://meteo.taram.ca"}',
    "Rspamd": 'clamp_max(count(rspamd_config), 1)',
    "Website": 'probe_success{instance="https://taram.ca"}',
    "Wiki": 'probe_success{instance="https://wiki.taram.ca"}',
}


def availability_query(query: str) -> str:
    """Percentage of the last 24h that the query was 1, counting the steps without a series as 0."""
    return f"avg_over_time((max({query}) or vector(0))[24h:]) * 100"


async def get_service_status(prometheus: Prometheus, name: str, query: str) -> ServiceStatus:
    """Get the status of a service, unknown when Prometheus can't tell."""
    try:
        up, availability = await asyncio.gather(
            prometheus.query(query),
            prometheus.query(availability_query(query)),
        )
    except PrometheusError as e:
        logger.warning("Failed to get the status of %(name)s: %(error)s", {
            "name": name,
            "error": e,
        })
        return ServiceStatus(name=name, status="unknown")

    return ServiceStatus(
        name=name,
        status="up" if up else "down",
        availability_24h=availability,
    )


@app.get("/api/status", response_model=OverallStatus)
async def get_status(prometheus: PrometheusDep):
    """Get overall status of all services."""
    services = await asyncio.gather(*(
        get_service_status(prometheus, name, query)
        for name, query in SERVICES.items()
    ))

    statuses = {s.status for s in services}
    if "down" in statuses:
        overall_status = "degraded"
    elif "unknown" in statuses:
        overall_status = "unknown"
    else:
        overall_status = "operational"

    return OverallStatus(
        status=overall_status,
        services=services
    )


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(content=generate_latest(REGISTRY), headers={
        "Content-Type": CONTENT_TYPE_LATEST,
    })
