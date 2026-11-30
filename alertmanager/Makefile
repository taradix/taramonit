include ../config.mk

check:
	@echo "==> Validating Alertmanager config..."
	@$(VALIDATE) -v $(CURDIR)/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro --entrypoint amtool $(call IMAGE,alertmanager) \
		check-config /etc/alertmanager/alertmanager.yml
