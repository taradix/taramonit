"""Service fixtures."""

import os
from functools import partial

import pytest
from httpx import Client
from pytest_xdocker.compose import ComposeServer, PullPolicy


@pytest.fixture(scope="session")
def env_vars():
    """Environment variables for the services."""
    return {
        "CERT_SELF_SIGNED": "1",
        "CERT_RELOAD_INTERVAL": "1",
        "SERVER_HOSTNAME": "test.local",
        "GRAFANA_ADMIN_PASSWORD": "test",
        "TELEGRAM_BOT_TOKEN": "test",
        "TELEGRAM_CHAT_ID": "1",
    }


@pytest.fixture(scope="session")
def env_file(env_vars, request):
    """Environment file containing `env_vars`.

    Cached for troubleshooting purposes.
    """
    env_file = request.config.cache.makedir("taramonit") / "env"
    with env_file.open("w") as f:
        for k, v in env_vars.items():
            f.write(f"{k}={v}\n")

    return env_file


@pytest.fixture(scope="session")
def compose_server(env_file, process, request):
    """Compose server built from source, or for the prebuilt images tagged IMAGE_TAG."""
    image_tag = os.environ.get("IMAGE_TAG")
    return partial(
        ComposeServer,
        env_file=env_file,
        compose_files=[request.config.rootpath.parent / "compose.yml"],
        build=not image_tag,
        pull=PullPolicy.MISSING if image_tag else None,
        process=process,
    )


@pytest.fixture(scope="session")
def certbot_service(compose_server):
    """Certbot service fixture, with a self-signed dev cert."""
    server = compose_server("Ready")
    with server.run("certbot") as service:
        yield service


@pytest.fixture(scope="session")
def nginx_service(compose_server):
    """Nginx service fixture."""
    server = compose_server("start worker process")
    with server.run("nginx") as service:
        yield service


@pytest.fixture(scope="session")
def alertmanager_service(compose_server):
    """Alertmanager service fixture."""
    server = compose_server("Listening on")
    with server.run("alertmanager") as service:
        yield service


@pytest.fixture
def nginx_client(nginx_service):
    """Client to the nginx service fixture, over the self-signed dev cert."""
    url = f"https://{nginx_service.ip}"
    with Client(base_url=url, timeout=5.0, verify=False) as client:  # noqa: S501
        yield client
