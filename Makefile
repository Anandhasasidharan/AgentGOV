.PHONY: test test-unit test-integration opa-up opa-down migrate

# Run the full unit test suite (no external services required)
test-unit:
	.venv/bin/python -m pytest app/tests/ -x -q --ignore=app/tests/test_policy_integration.py

# Apply pending Alembic migrations to the configured database
migrate:
	.venv/bin/alembic -c app/alembic.ini upgrade head

# Run OPA-backed policy integration tests (skips if AGENTGOV_OPA_HOST unset)
test-integration: opa-up
	@echo "Waiting for OPA to be ready..."
	@for i in $$(seq 1 30); do \
		if curl -sf http://localhost:8181/health >/dev/null 2>&1; then break; fi; \
		echo "  (attempt $$i)"; sleep 1; \
	done
	curl -sf http://localhost:8181/health >/dev/null 2>&1 || (echo "OPA failed to start" && docker compose logs opa && exit 1)
	AGENTGOV_OPA_HOST=localhost AGENTGOV_OPA_PORT=8181 .venv/bin/python -m pytest app/tests/test_policy_integration.py -v --tb=short

test: test-unit test-integration

opa-up:
	docker compose up -d opa

opa-down:
	docker compose stop opa