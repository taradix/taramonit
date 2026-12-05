"""Integration tests for the nginx service."""

from hamcrest import assert_that, contains_string, has_entries, has_properties, is_not, only_contains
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


def test_nginx_hides_alertmanager(alertmanager_service, nginx_client):
    response = nginx_client.get("/alertmanager/api/v2/silences")

    assert_that(response, has_properties(
        headers=has_entries({"content-type": is_not(contains_string("application/json"))}),
    ))


def test_nginx_status(nginx_service):
    response = get(f"http://{nginx_service.ip}:8080/nginx_status")

    assert_that(response, has_properties(
        status_code=200,
        text=contains_string("Active connections"),
    ))
