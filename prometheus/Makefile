include ../config.mk

check:
	@echo "==> Validating Prometheus config and rules..."
	@$(VALIDATE) -v $(CURDIR):/etc/prometheus:ro --entrypoint promtool $(call IMAGE,prometheus) \
		check config /etc/prometheus/prometheus.yml
