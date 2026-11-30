ENV := .env
SUBDIRS := backend frontend
TARGETS := setup check test coverage

-include $(ENV)

.PHONY: $(TARGETS) $(SUBDIRS)
$(TARGETS): $(SUBDIRS)
$(SUBDIRS):
	@$(MAKE) -C $@ $(MAKECMDGOALS)

NODE_MODULES := node_modules
TOUCH := node -e "import fs from 'fs'; const f=process.argv[1]; try{fs.utimesSync(f,new Date(),new Date())}catch{fs.closeSync(fs.openSync(f,'w'))}"

package-lock.json: package.json
	@echo "==> Updating lock file..."
	@npm install --package-lock-only

# Build node_modules with deps.
$(NODE_MODULES): package-lock.json
	@echo "==> Installing Node environment..."
	@npm install
	@$(TOUCH) $@

# Convenience target to build node_modules
.PHONY: setup
setup: $(NODE_MODULES)

# The image compose.yml pins for a service, which Renovate bumps.
IMAGE = $(or $(shell SERVER_HOSTNAME=check GF_ADMIN_PASS=check docker compose config --format json | jq -r '.services["$(1)"].image // empty'),$(error No image for $(1) in compose.yml))
# Each config is mounted where compose.yml mounts it; rule_files in
# prometheus.yml rely on it.
VALIDATE := docker run --rm --quiet

.PHONY: check
check: $(NODE_MODULES)
	@echo "==> Linting docker compose files..."
	@npm run lint
	@echo "==> Validating service configs..."
	@$(VALIDATE) -v $(CURDIR)/prometheus:/etc/prometheus:ro --entrypoint promtool $(call IMAGE,prometheus) \
		check config /etc/prometheus/prometheus.yml
	@$(VALIDATE) -v $(CURDIR)/alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro --entrypoint amtool $(call IMAGE,alertmanager) \
		check-config /etc/alertmanager/alertmanager.yml
	@$(VALIDATE) -v $(CURDIR)/alloy/config.river:/etc/alloy/config.river:ro $(call IMAGE,alloy) \
		validate /etc/alloy/config.river
	@$(VALIDATE) -v $(CURDIR)/blackbox_exporter/config.yml:/etc/blackbox_exporter/config.yml:ro $(call IMAGE,blackbox-exporter) \
		--config.file=/etc/blackbox_exporter/config.yml --config.check
	@$(VALIDATE) -v $(CURDIR)/tempo/tempo.yml:/etc/tempo.yml:ro $(call IMAGE,tempo) \
		-config.file=/etc/tempo.yml -config.verify=true

# The images of the checked-out commit, which CI tagged with its SHA.
deploy undeploy: export IMAGE_TAG ?= $(shell git rev-parse HEAD)

.PHONY: deploy
deploy:
	@echo "==> Pulling images..."
	@docker compose pull --quiet
	@echo "==> Stopping and recreating services..."
	@docker compose up --detach --remove-orphans --wait
	@echo "==> Removing unused images older than a week..."
	@docker image prune --all --force --filter "until=168h"
	@echo "==> Deployment complete!"
	@docker compose ps

.PHONY: undeploy
undeploy:
	@echo "==> Stopping services..."
	@docker compose down
	@echo "==> Services stopped"

.PHONY: clean
clean:
	@echo "==> Cleaning ignored files..."
	@git clean -Xfd

.DEFAULT_GOAL := test
