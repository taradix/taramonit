# Included by the service config directories, which only have a check target.
# It validates the config with the tool of the image compose.yml pins, which
# Renovate bumps, mounted where compose.yml mounts it.

COMPOSE_FILE := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))compose.yml)

# The image compose.yml pins for a service.
IMAGE = $(or $(shell SERVER_HOSTNAME=check GRAFANA_ADMIN_PASSWORD=check docker compose -f $(COMPOSE_FILE) config --format json | jq -r '.services["$(1)"].image // empty'),$(error No image for $(1) in compose.yml))

VALIDATE := docker run --rm --quiet

.PHONY: setup check test coverage
setup test coverage: ;

.DEFAULT_GOAL := test
