include ../config.mk

check:
	@echo "==> Validating Alloy config..."
	@$(VALIDATE) -v $(CURDIR)/config.river:/etc/alloy/config.river:ro $(call IMAGE,alloy) \
		validate /etc/alloy/config.river
