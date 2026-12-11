"""Integration tests for the nginx service."""

import socket
import ssl
import subprocess
import time

from hamcrest import assert_that, contains_string, has_entries, has_key, has_properties, is_not, only_contains
from httpx import Client, get, post


def test_nginx_redirects_http_to_https(nginx_service):
    with Client(base_url=f"http://{nginx_service.ip}") as client:
        response = client.get("/api/status")

    assert_that(response, has_properties(
        status_code=301,
        headers=has_entries(location=f"https://{nginx_service.ip}/api/status"),
    ))


def test_nginx_proxies_api(nginx_client):
    response = nginx_client.get("/api/status")

    assert_that(response, has_properties(
        status_code=200,
        headers=has_entries({"content-type": "application/json"}),
    ))


def test_nginx_proxies_frontend(nginx_client):
    response = nginx_client.get("/")

    assert_that(response, has_properties(
        status_code=200,
        headers=has_entries({"content-type": contains_string("text/html")}),
    ))


def test_nginx_proxies_only_the_watchdog(alertmanager_service, nginx_client):
    post(
        f"http://{alertmanager_service.ip}:9093/api/v2/alerts",
        json=[{"labels": {"alertname": "Watchdog"}}, {"labels": {"alertname": "Other"}}],
    ).raise_for_status()

    response = nginx_client.get("/watchdog")

    assert_that(response, has_properties(status_code=200))
    assert_that([alert["labels"]["alertname"] for alert in response.json()], only_contains("Watchdog"))


def test_nginx_watchdog_is_read_only(alertmanager_service, nginx_client):
    response = nginx_client.post("/watchdog", json=[])

    assert_that(response, has_properties(status_code=403))


def test_nginx_takes_proxy_protocol_on_8443(nginx_service):
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    with socket.create_connection((nginx_service.ip, 8443), timeout=5) as sock:
        sock.sendall(b"PROXY TCP4 203.0.113.7 192.0.2.1 12345 8443\r\n")
        with context.wrap_socket(sock) as tls:
            tls.sendall(b"GET /api/status HTTP/1.1\r\nHost: test.local\r\nConnection: close\r\n\r\n")
            response = tls.recv(1024)

    assert_that(response.decode(), contains_string("HTTP/1.1 200"))


def test_nginx_status(nginx_service):
    response = get(f"http://{nginx_service.ip}:8080/nginx_status")

    assert_that(response, has_properties(
        status_code=200,
        text=contains_string("Active connections"),
    ))


def test_nginx_sets_hsts_with_preload(nginx_client):
    response = nginx_client.get("/")

    assert_that(response.headers, has_entries({
        "strict-transport-security": "max-age=31536000; includeSubDomains; preload",
    }))


def test_nginx_sets_csp_on_the_app(nginx_client):
    response = nginx_client.get("/")

    assert_that(response.headers, has_entries({
        "content-security-policy": contains_string("default-src 'self'"),
    }))


def test_nginx_omits_csp_on_grafana(nginx_client):
    response = nginx_client.get("/grafana/")

    assert_that(response.headers, is_not(has_key("content-security-policy")))


def test_nginx_omits_deprecated_xss_protection(nginx_client):
    response = nginx_client.get("/")

    assert_that(response.headers, is_not(has_key("x-xss-protection")))


def _served_cert(ip):
    context = ssl._create_unverified_context()  # noqa: S323
    with socket.create_connection((ip, 443), timeout=10) as sock, context.wrap_socket(sock) as tls:
        return tls.getpeercert(binary_form=True)


def test_nginx_reloads_on_cert_change(nginx_service, compose_server):
    """nginx should pick up a rotated certificate without a Docker-socket signal."""
    before = _served_cert(nginx_service.ip)

    # Overwrite the served certificate directly on the shared volume, bypassing
    # the deploy-hook, so only the in-container watcher can trigger the reload.
    rotate = (
        "openssl req -x509 -newkey rsa:2048 -nodes -days 1 "
        "-subj /CN=rotated.test.local "
        "-keyout /etc/letsencrypt/live/privkey.pem "
        "-out /etc/letsencrypt/live/fullchain.pem"
    )
    subprocess.run(
        ["docker", "exec", compose_server.full_name("certbot"), "sh", "-c", rotate],
        check=True,
        capture_output=True,
    )

    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if _served_cert(nginx_service.ip) != before:
            return
        time.sleep(1)

    raise AssertionError("nginx did not reload after the certificate changed")
