"""Service fixtures."""

import os
from functools import partial

import pytest
from httpx import Client
from pytest_xdocker.compose import ComposeServer


@pytest.fixture(scope="session")
def env_vars():
    """Environment variables for the services."""
    return {
        "CERT_SELF_SIGNED": "1",
        "SERVER_HOSTNAME": "test.local",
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


class PulledComposeServer(ComposeServer):
    """Compose server that pulls the images instead of building them."""

    def prepare_func(self, controldir):
        data = super().prepare_func(controldir)
        command = self.compose().up(controldir.basename).with_optionals("--no-build", "--pull=missing")
        if self.recreate:
            command = command.with_force_recreate().with_optionals("--no-deps")
        return data._replace(args=command)


@pytest.fixture(scope="session")
def compose_server(env_file, process, request):
    """Compose server built from source, or for the prebuilt images tagged IMAGE_TAG."""
    server = PulledComposeServer if os.environ.get("IMAGE_TAG") else ComposeServer
    return partial(
        server,
        env_file=env_file,
        compose_files=[request.config.rootpath.parent / "compose.yml"],
        process=process,
    )


@pytest.fixture(scope="session")
def nginx_service(compose_server):
    """Nginx service fixture."""
    server = compose_server("start worker process")
    with server.run("nginx") as service:
        yield service


@pytest.fixture
def nginx_client(nginx_service):
    """Client to the nginx service fixture, over the self-signed dev cert."""
    url = f"https://{nginx_service.ip}"
    with Client(base_url=url, timeout=5.0, verify=False) as client:  # noqa: S501
        yield client
