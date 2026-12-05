# Common commands. Docker targets use docker compose; local targets use .venv.
ifeq ($(OS),Windows_NT)
# Native Windows (see README, "Run on Windows"): Python from .venv, GDAL and
# GEOS from the local .winenv environment.
PY ?= $(CURDIR)/.venv/Scripts/python.exe
WINENV ?= $(CURDIR)/.winenv
export GDAL_LIBRARY_PATH ?= $(WINENV)/Library/bin/gdal.dll
export GEOS_LIBRARY_PATH ?= $(WINENV)/Library/bin/geos_c.dll
export PROJ_DATA ?= $(WINENV)/Library/share/proj
export PYTHONUTF8 ?= 1
else
PY ?= .venv/bin/python
endif
COMPOSE ?= docker compose

.PHONY: help up down logs build migrate superuser shell lint fmt check \
        messages compilemessages venv run worker test bdd bdd-quick bdd-tour bdd-install models \
        win-db-init win-db-start win-db-stop

help:
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk -F':.*?## ' '{printf "  %-16s %s\n", $$1, $$2}'

up: ## Start db, app and worker with docker compose
	$(COMPOSE) up --build

down: ## Stop containers
	$(COMPOSE) down

logs: ## Follow app and worker logs (magic links appear here in dev)
	$(COMPOSE) logs -f app worker

build: ## Build images
	$(COMPOSE) build

migrate: ## Apply migrations in the app container
	$(COMPOSE) run --rm app sh -c "python manage.py migrate && python manage.py createcachetable"

superuser: ## Create an admin user in the app container
	$(COMPOSE) run --rm app python manage.py createsuperuser

shell: ## Django shell in the app container
	$(COMPOSE) run --rm app python manage.py shell

# --- Without Docker (needs a local Postgres with PostGIS + pgvector) ---------
venv: ## Create .venv with dev dependencies (uses uv)
	uv venv .venv && uv pip install --python .venv -r requirements-dev.txt

models: ## Download the matching model weights (about 460 MB) into .models/, checksums verified
	$(PY) manage.py download_models

# --- Unit tests of pure logic (see README): no database, no browser ----------
# Development settings are enough here: nothing these tests sign leaves the
# process, and without DJANGO_DEBUG the settings demand the production
# security variables. Django's test runner turns DEBUG off again itself.
test: export DJANGO_DEBUG ?= 1
test: compilemessages
test: ## Unit tests of the pure logic, in seconds (no database, no browser)
	$(PY) manage.py test $(TEST_ARGS)

# --- BDD scenarios against the live app (see README) ------------------------
bdd-install: ## Install the BDD suite's dependencies into .venv
	uv pip install --python .venv -r requirements-bdd.txt

bdd: compilemessages
bdd: ## Run every BDD scenario, in BDD_SHARDS (4) separate app environments at once
	$(PY) bdd/run.py $(BDD_ARGS)

# The inner loop while building; `make bdd` stays the gate. Left out: the
# look-alike matching (real models), the short-expiry instance's waits and
# the small limits' waits (README, "BDD scenarios").
bdd-quick: compilemessages
bdd-quick: ## Every BDD scenario except @matching, @short_expiry and @small_limits
	$(PY) bdd/run.py "--tags=not @tour and not @matching and not @short_expiry and not @small_limits" $(BDD_ARGS)

# One environment: the pictures go to bdd/artifacts/tour/, not a shard's folder.
bdd-tour: export BDD_SHARDS = 1
bdd-tour: compilemessages
bdd-tour: ## Save phone-size screenshots of the main pages to bdd/artifacts/tour/
	$(PY) bdd/run.py --tags=@tour $(BDD_ARGS)

run: compilemessages
run: ## Run the dev server locally
	$(PY) manage.py migrate && $(PY) manage.py createcachetable && $(PY) manage.py runserver

worker: ## Run the background worker locally
	$(PY) manage.py run_worker

lint: ## Lint and check formatting
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

fmt: ## Format code
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .

check: ## Django system checks and missing-migration check
	$(PY) manage.py check
	$(PY) manage.py makemigrations --check --dry-run

.PHONY: audit deploy-check

audit: ## Check every pinned dependency against the PyPI advisory database (pip-audit)
	$(PY) -m pip_audit --disable-pip --no-deps -r requirements.txt -r requirements-dev.txt -r requirements-bdd.txt

# Production-like settings for Django's deployment checks: HTTPS behind one
# proxy, one year of HSTS. The secret key is made up on the spot.
deploy-check: export DJANGO_DEBUG = 0
deploy-check: export DJANGO_SECRET_KEY = $(shell $(PY) -c "import secrets; print(secrets.token_urlsafe(50))")
deploy-check: export DJANGO_ALLOWED_HOSTS = repici.example
deploy-check: export DJANGO_SECURE_COOKIES = 1
deploy-check: export DJANGO_BEHIND_TLS_PROXY = 1
deploy-check: export DJANGO_SSL_REDIRECT = 1
deploy-check: export DJANGO_HSTS_SECONDS = 31536000
deploy-check: export DJANGO_HSTS_INCLUDE_SUBDOMAINS = 1
deploy-check: export NUM_PROXIES = 1
deploy-check: export CONTACT_EMAIL = kontakt@repici.example
deploy-check: export OPERATOR_EMAIL = operater@repici.example
# Message photos' folder, required with DJANGO_DEBUG=0 and filesystem storage.
deploy-check: export PRIVATE_MEDIA_ROOT = $(CURDIR)/private-media
# security.W021 (HSTS preload) is the owner's open decision, not a forgotten
# setting (docs/NEEDS_OWNER.md); gis.W001 is about an old GDAL, not deployment.
deploy-check: export DJANGO_SILENCED_CHECKS = security.W021,gis.W001
deploy-check: ## Django's deployment checks (check --deploy) with production-like settings
	$(PY) manage.py check --deploy --fail-level WARNING

# Croatian only, without locations, so a run changes no line it need not.
# locale/en is kept by hand (docs/DECISIONS.md, "Croatian and English").
messages: ## Extract translatable strings into locale/hr
	$(PY) manage.py makemessages -l hr --ignore=.venv --ignore=staticfiles --ignore=bdd --no-location

# Every target that serves pages or runs tests compiles first: builders
# commit .po files only, so a committed .mo may be older than its .po.
compilemessages: export DJANGO_DEBUG ?= 1
# Touched first: compilemessages skips a .po older than its .mo, and a .mo
# checked out again is newer than the .po it was not compiled from.
compilemessages: ## Compile translations (.po -> .mo)
	$(PY) -c "import pathlib; [p.touch() for p in pathlib.Path('locale').glob('*/LC_MESSAGES/*.po')]"
	$(PY) manage.py compilemessages -l hr -l en --ignore=.venv --ignore=.winenv --ignore=.claude

# --- Native Windows: a local Postgres in .pgdata (see README) ----------------
# One plain command per recipe, so they work under both cmd.exe and sh.
PG ?= $(WINENV)/pgsql/bin

win-db-init: ## Windows: create the local database cluster in .pgdata (user pet)
	$(PG)/initdb -D .pgdata -U pet -A trust -E UTF8 --locale=C

win-db-start: ## Windows: start the local Postgres on port 5432
	$(PG)/pg_ctl -D .pgdata -l .pgdata/server.log -w start

win-db-stop: ## Windows: stop the local Postgres
	$(PG)/pg_ctl -D .pgdata -m fast stop
