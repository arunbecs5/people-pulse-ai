.PHONY: test web-test compose seed-demo services

test:
	pip install -r requirements.txt
	pytest

web-test:
	cd apps/web && npm install && npm test && npm run build

compose:
	docker compose up --build

seed-demo:
	python database/seed/seed_demo.py

services:
	python infrastructure/scripts/run_local_services.py
