# Shortcuts for running Ansible-NAS. Run these on the NAS, from the repo folder, as your own user
# (not with sudo): ansible-playbook asks for your sudo password itself (-K).
#
#   make check                       dry run of everything (check mode)
#   make diff TAGS=traefik,samba     dry run of some roles, showing file changes
#   make run                         apply everything
#   make run TAGS=nextcloud          apply only some roles
#   make fresh                       fresh install of puddletag, paperless_ng and nextcloud
#
# Variables you can override:  TAGS, ARGS (extra ansible-playbook flags), INVENTORY, VAULT_ARGS,
# DOCKER_HOME (must match docker_home in your inventory), CONFIRM=yes (skip reset prompts).

INVENTORY   ?= inventories/pooter/inventory
PLAYBOOK    ?= nas.yml
VAULT_ARGS  ?= --ask-vault-pass
DOCKER_HOME ?= /docker
BACKUP_DIR  ?= $(DOCKER_HOME)/_reset-backups
TAGS        ?=
ARGS        ?=

ANSIBLE_PLAYBOOK := ansible-playbook -i $(INVENTORY) $(PLAYBOOK) -b -K $(VAULT_ARGS) $(if $(TAGS),--tags $(TAGS)) $(ARGS)
STAMP := $(shell date +%Y%m%d-%H%M%S)

.PHONY: help galaxy check diff run lint fresh reset-puddletag reset-paperless reset-nextcloud

help:
	@sed -n '1,14p' $(firstword $(MAKEFILE_LIST)) | sed 's/^# \{0,1\}//'

## Install the Galaxy roles and collections from requirements.yml
galaxy:
	ansible-galaxy install -r requirements.yml --force

## Dry run: report what would change, change nothing
check:
	$(ANSIBLE_PLAYBOOK) --check

## Dry run with file diffs. Diffs can include secrets (e.g. templated tokens): don't paste them anywhere.
diff:
	$(ANSIBLE_PLAYBOOK) --check --diff

## Apply the playbook
run:
	$(ANSIBLE_PLAYBOOK)

## Same checks as CI and pre-commit
lint:
	yamllint .
	ansible-lint nas.yml
	ansible-playbook --syntax-check -i tests/inventories/integration_testing/inventory $(PLAYBOOK)

# Fresh install = remove the app's containers and network, and move its data folder into
# $(BACKUP_DIR)/<app>-<timestamp> (nothing is deleted; move it back to undo).
# $(1) = app name, $(2) = containers, $(3) = network ('-' for none), $(4) = data folder
define reset_app
	@echo "Fresh install of $(1): removes containers [$(2)] and moves $(4) to $(BACKUP_DIR)/$(1)-$(STAMP)"
	@if [ "$(CONFIRM)" != yes ]; then printf 'Continue? [y/N] '; read answer; [ "$$answer" = y ] || { echo "Aborted."; exit 1; }; fi
	sudo docker rm -f $(2) >/dev/null 2>&1 || true
	@if [ "$(3)" != "-" ]; then sudo docker network rm $(3) >/dev/null 2>&1 || true; fi
	@if sudo test -e "$(4)"; then \
		sudo mkdir -p "$(BACKUP_DIR)" && sudo mv "$(4)" "$(BACKUP_DIR)/$(1)-$(STAMP)" && \
		echo "Moved $(4) to $(BACKUP_DIR)/$(1)-$(STAMP)"; \
	else echo "$(4) does not exist, nothing to move"; fi
endef

reset-puddletag:
	$(call reset_app,puddletag,puddletag,-,$(DOCKER_HOME)/puddletag)

## Keeps your documents in documents_root/paperless (media, consume); only app state is reset.
reset-paperless:
	$(call reset_app,paperless_ng,paperless-uiserver paperless-db paperless-redis,paperless_ng,$(DOCKER_HOME)/paperless_ng)

reset-nextcloud:
	$(call reset_app,nextcloud,nextcloud nextcloud-db,nextcloud,$(DOCKER_HOME)/nextcloud)

## Reset all three, then deploy just those roles
fresh: reset-puddletag reset-paperless reset-nextcloud
	$(MAKE) run TAGS=puddletag,paperless_ng,nextcloud
