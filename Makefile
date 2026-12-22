.PHONY: setup test

# Instala Python 3.13 y las librerías con las versiones de uv.lock.
setup:
	uv sync --locked

test: setup
	uv run --locked pytest
