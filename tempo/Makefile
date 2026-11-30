include ../docker.mk

check:
	@echo "==> Validating Tempo config..."
	@$(VALIDATE) -v $(CURDIR)/tempo.yml:/etc/tempo.yml:ro $(call IMAGE,tempo) \
		-config.file=/etc/tempo.yml -config.verify=true
