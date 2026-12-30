.PHONY: setup test descargar referencias piloto serie externas indices concentrados informe replica all actualizar publicar

# Los pasos dependen del anterior: nunca se ejecutan a la vez.
.NOTPARALLEL:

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

# Descarga las dos series externas de contraste.
externas: setup
	uv run --locked python -m expochile.cli externas

# Calcula los índices de 2012-2026. Requiere make serie y make externas.
indices: setup
	uv run --locked python -m expochile.cli indices

# Reparte la distancia de los concentrados con el índice del Banco Central. El informe cita
# el resultado, que no entra al cálculo de los índices. Requiere make serie y make indices.
concentrados: setup
	uv run --locked python -m expochile.cli concentrados

# Prepara cifras, cuadros y gráficos, y compone informe/informe.html con Quarto.
informe: setup
	@command -v quarto >/dev/null || { echo "Falta Quarto: https://quarto.org/docs/get-started/"; exit 1; }
	uv run --locked python -m expochile.cli informe
	cd informe && quarto render informe.qmd

# Recalcula la respuesta desde los archivos originales, sin el código del proyecto, y la
# compara con lo publicado. Requiere make descargar.
replica: setup
	uv run --locked python -I replica/replica.py

# Todo el proceso, desde la descarga hasta el informe.
all: descargar externas referencias piloto serie indices concentrados informe

# Ciclo mensual: igual que all, sin el piloto, que no cambia.
actualizar: descargar externas referencias serie indices concentrados informe

# Sube informe/informe.html, tal como está, a la rama gh-pages. Revisarlo antes.
publicar:
	@test -f informe/informe.html || { echo "Falta el informe: ejecuta make informe"; exit 1; }
	@vacio=$$(git hash-object -w /dev/null); \
	pagina=$$(git hash-object -w informe/informe.html); \
	arbol=$$(printf '100644 blob %s\t.nojekyll\n100644 blob %s\tindex.html\n' $$vacio $$pagina | git mktree); \
	previo=$$(git rev-parse -q --verify refs/heads/gh-pages); \
	nuevo=$$(git commit-tree $$arbol $${previo:+-p $$previo} -m "Publica el informe"); \
	git update-ref refs/heads/gh-pages $$nuevo && git push origin gh-pages
