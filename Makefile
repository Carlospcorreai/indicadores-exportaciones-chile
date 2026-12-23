.PHONY: setup test descargar referencias piloto serie

# Instala Python 3.13 y las librerías con las versiones de uv.lock.
setup:
	uv sync --locked

# No usa internet, salvo para instalar las librerías la primera vez.
test: setup
	uv run --locked pytest

# Descarga lo nuevo o modificado (unos 117 MB la primera vez) y revisa las columnas.
descargar: setup
	uv run --locked python -m expochile.cli descargar

# Convierte códigos, clasificadores, correlaciones y tablas oficiales a Parquet.
referencias: setup
	uv run --locked python -m expochile.cli referencias

# Limpia los años del piloto y calcula indicadores, validación, IVU y sensibilidad.
piloto: setup
	uv run --locked python -m expochile.cli piloto

# Limpia 2012-2026 y calcula indicadores, conciliación y cobertura.
serie: setup
	uv run --locked python -m expochile.cli serie
