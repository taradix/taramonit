include ../docker.mk

check:
	@echo "==> Validating blackbox exporter config..."
	@$(VALIDATE) -v $(CURDIR)/config.yml:/etc/blackbox_exporter/config.yml:ro $(call IMAGE,blackbox-exporter) \
		--config.file=/etc/blackbox_exporter/config.yml --config.check
