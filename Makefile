# Common commands. Docker targets use docker compose; local targets use .venv.
PY ?= .venv/bin/python
COMPOSE ?= docker compose

.PHONY: help up down logs build migrate superuser shell lint fmt check \
        messages compilemessages venv run worker bdd bdd-tour bdd-install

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

# --- BDD scenarios against the live app (see README) ------------------------
bdd-install: ## Install the BDD suite's dependencies into .venv
	uv pip install --python .venv -r requirements-bdd.txt

bdd: ## Run every BDD scenario against a freshly started app (DB pet_bdd)
	$(PY) bdd/run.py $(BDD_ARGS)

bdd-tour: ## Save phone-size screenshots of the main pages to bdd/artifacts/tour/
	$(PY) bdd/run.py --tags=@tour $(BDD_ARGS)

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

messages: ## Extract translatable strings into locale/hr
	$(PY) manage.py makemessages -l hr --ignore=.venv --ignore=staticfiles --ignore=bdd --no-location

compilemessages: ## Compile translations (.po -> .mo)
	$(PY) manage.py compilemessages -l hr --ignore=.venv
