# Paquete de replicación

Describe los datos, los programas y los pasos para repetir los resultados de "Precio y cantidad en las exportaciones de Chile, 2012–2026". Sigue, en líneas generales, la [plantilla de los editores de datos en ciencias sociales](https://social-science-data-editors.github.io/template_README/), que usa la American Economic Association.

## 1. Disponibilidad de los datos

Todos los datos son públicos y se descargan sin costo. El repositorio no incluye los archivos originales de Aduanas, porque su sitio reserva los derechos. Incluye las tablas agregadas que sostienen cada cifra, en `informe/datos/`.

El 31 de diciembre de 2026 Aduanas respondió una consulta del autor sobre el uso de sus datos. La información de su sitio es pública, se puede usar en investigaciones y publicaciones con mención de la fuente, y se pueden incluir muestras de registros. La respuesta no se refiere a la redistribución de los archivos completos, que siguen fuera del repositorio.

| Fuente | Contenido | Condiciones | Incluida |
|---|---|---|---|
| [Servicio Nacional de Aduanas](https://www.aduana.cl/) | Operaciones de salida 2012–2026, tablas oficiales, códigos, clasificadores y correlaciones: 15 archivos anuales y 67 de referencia | Uso permitido con mención de la fuente, según respondió al autor. Su sitio reserva los derechos | No. `make descargar` los obtiene |
| [Banco Mundial](https://www.worldbank.org/en/research/commodity-markets), Commodity Price Data | Precios mensuales del cobre y de otros productos | CC BY 4.0 | Promedios anuales y precio mensual del cobre |
| [Banco Central de Chile](https://si3.bcentral.cl/Siete/ES/Siete/Cuadro/CAP_BDP/MN_BDP42/BP6M_IND_EXPORT_CR2018_B), Base de Datos Estadísticos | Índices de precio y de valor de exportaciones | Uso permitido con cita. Información propiedad del Banco Central | Series anuales |
| Banco Central de Chile, [*Indicadores de Comercio Exterior*](https://si3.bcentral.cl/estadisticas/principal1/informes/se/comex/indicadores.html) | Cantidad exportada de concentrado de cobre, 2013–2020 | Se pueden reproducir fragmentos con mención de la fuente, el título y el autor | Sí, en `contraste/banco_central.csv`, transcrita de los PDF |
| [Comisión Chilena del Cobre](https://www.cochilco.cl/) (Cochilco), anuarios e informe de concentrados | Cobre fino exportado en concentrados, 2012–2025 | Reproducción permitida con mención de la fuente | Sí, en `contraste/cochilco.csv`, transcrita de los PDF |

**Citas de los datos**

- Servicio Nacional de Aduanas de Chile. [*Base de datos de operaciones de salida*](https://www.aduana.cl/base-de-datos-operaciones-de-salida/aduana/2024-11-12/153724.html), 2012–2026. Descarga del 22 de diciembre de 2026.
- Servicio Nacional de Aduanas de Chile. [*Exportación por código arancelario*](https://www.aduana.cl/exportacion-por-codigo-arancelario/aduana/2018-12-14/095532.html) y [*Exportación por productos*](https://www.aduana.cl/exportacion-por-productos/aduana/2020-04-02/091449.html). Descarga del 22 de diciembre de 2026.
- Banco Mundial. [*Commodity Price Data (The Pink Sheet)*](https://www.worldbank.org/en/research/commodity-markets), precios mensuales. Descarga del 23 de diciembre de 2026.
- Banco Central de Chile. *Base de Datos Estadísticos*, [índices de precio](https://si3.bcentral.cl/Siete/ES/Siete/Cuadro/CAP_BDP/MN_BDP42/BP6M_IND_EXPORT_CR2018_B) y de [valor](https://si3.bcentral.cl/Siete/ES/Siete/Cuadro/CAP_BDP/MN_BDP42/BP6M_INV_EXPORT_A_CR2018_B) de exportaciones, 2018 = 100. Descarga del 23 de diciembre de 2026.
- Banco Central de Chile. [*Indicadores de Comercio Exterior*](https://si3.bcentral.cl/estadisticas/principal1/informes/se/comex/indicadores.html), informes del cuarto trimestre de 2014 a 2020. Consulta del 29 de diciembre de 2026. `contraste/banco_central.csv` trae el enlace, el cuadro y la huella SHA-256 de cada PDF.
- Comisión Chilena del Cobre. *Anuario de estadísticas del cobre y otros minerales*, ediciones 1999–2018 y 2005–2024, y *Mercado de concentrados e industria de fundiciones 2026*. Consulta del 29 de diciembre de 2026. `contraste/cochilco.csv` trae el enlace, el cuadro y la huella SHA-256 de cada PDF. La edición 2025 y su base de datos, consultadas el 31 de diciembre de 2026, solo comprueban esa serie.

**Versión de los datos.** `manifest/descargas.csv` registra la dirección, la fecha de descarga, el tamaño y la huella SHA-256 de cada archivo. Aduanas publica dentro de los primeros diez días hábiles de cada mes y actualiza el archivo del año en curso. No actualiza de forma periódica los de años anteriores, aunque puede reemplazarlos. Si una huella cambia, el proceso conserva ambas versiones y los resultados pueden variar.

**Licencias.** El código tiene licencia MIT. Los textos, las figuras y las tablas tienen los derechos reservados, y se pueden usar para verificar los resultados. Las [condiciones](../README.md#licencia-y-derechos-de-autor) están en el README.

**Declaración para el artículo.** "Los datos de exportaciones son públicos y provienen del Servicio Nacional de Aduanas de Chile, que permite usarlos en publicaciones con mención de la fuente (comunicación personal, 31 de diciembre de 2026). Los archivos originales no se redistribuyen, porque su sitio reserva los derechos. El repositorio contiene el código que los descarga, la huella de cada archivo usado y las tablas agregadas."

## 2. Requisitos

| Requisito | Detalle |
|---|---|
| Sistema | El proceso completo se ejecutó en macOS 27 con 8 GB de memoria. En Ubuntu corren las pruebas automáticas |
| Programas | `make`, [`uv`](https://docs.astral.sh/uv/), [Quarto](https://quarto.org/docs/get-started/) 1.5 y `bsdtar` (en Ubuntu, paquete `libarchive-tools`) |
| Python | 3.13. `uv` lo instala junto con las librerías, en las versiones de `uv.lock` |
| Memoria y disco | Unos 3 GB de memoria y 0,5 GB de disco |
| Azar | Algunas pruebas usan números aleatorios, con semilla fija. Los índices y la descomposición no dependen de ellos |

## 3. Pasos

```sh
make test      # pruebas, sin descargar datos
make all       # descarga, cálculo e informe
make replica   # réplica independiente, después de make descargar
```

| Paso | Programa | Resultado | Tiempo aproximado |
|---|---|---|---|
| `make descargar` | `descarga.py`, `enlaces.py`, `esquemas.py` | Archivos originales en `data/crudos/` | Según la conexión (117 MB) |
| `make externas` | `externas.py` | Series del Banco Mundial y del Banco Central | Según la conexión |
| `make referencias` | `referencias.py` | Códigos, clasificadores y tablas oficiales | 11 s |
| `make piloto` | `resultados.py`, `celdas.py`, `ivu.py` | Prueba inicial 2023–2024 | 9 s |
| `make serie` | `limpieza.py`, `atipicos.py`, `validacion.py`, `conciliacion.py`, `cobertura.py` | Base limpia, registros atípicos y conciliación | 51 s |
| `make indices` | `indices.py`, `familias.py`, `cobre.py` | Índices, descomposición y variantes | 2 min 22 s |
| `make concentrados` | `concentrados.py` | `contraste/concentrados.csv` y `contraste/reparto.csv` | Unos segundos |
| `make informe` | `informe.py`, `tablero.py`, `graficos.py`, Quarto | Tablas publicadas e `informe/informe.html` | 4 s |
| `make replica` | `replica/replica.py` | Comparación con lo publicado | 1 minuto |

Los tiempos se midieron el 23 de diciembre de 2026 en un clon limpio, con los archivos originales ya descargados, en un equipo de 8 núcleos. Los programas están en `src/expochile/` y las consultas, en `sql/`. `informe/datos/SHA256SUMS` permite comprobar que una corrida da los mismos archivos.

## 4. Origen de cada cuadro y figura

Los cuadros y las figuras usan las tablas de `informe/datos/`. Los cuadros los escribe `src/expochile/informe.py`; las figuras, `src/expochile/graficos.py`, y el tablero, `src/expochile/tablero.py` con `informe/tablero.js`.

| Elemento del informe | Tabla de origen | Paso que la calcula |
|---|---|---|
| Tablero | `tablero_fob.csv`, `tablero_sumas.csv`, `comparables.csv`, `cobre_mensual.csv` | `serie`, `indices`, `externas` |
| Figura y cuadros: dólares FOB y valor deflactado | `valor_deflactado.csv`. El rango usa además `indices.csv` y `directa.csv` | `informe`, con tablas de `serie` e `indices` |
| Cuadro: descomposición 2012–2025 | `descomposicion.csv` | `indices` |
| Figura: variación anual y sus componentes | `descomposicion.csv` | `indices` |
| Figura: índices del cobre | `indices.csv` | `indices` |
| Figura: productos no cobre con mayor efecto | `categorias.csv` | `indices` |
| Figura y cuadros: índices de no cobre, valor unitario y cantidad por año | `indices.csv` | `indices` |
| Cuadro: controles con y sin registros atípicos | `indices.csv`, `directa.csv`, `contrastes.csv`, `cobre_mensual.csv` | `indices` |
| Cuadros: enero a noviembre de 2026 | `valor_deflactado.csv`, `descomposicion.csv` | `informe`, `indices` |
| Cuadro: variantes | `variantes.csv` | `indices` |
| Cuadro: año de inicio | `descomposicion.csv` | `indices` |
| Cuadro: contraste externo | `contrastes.csv` | `indices` |
| Texto: distancia de los concentrados con el Banco Central | `contraste/concentrados.csv`, `contraste/reparto.csv` y `contraste/banco_central.csv` | `concentrados`. La última se transcribió de los PDF |
| Regla de registros atípicos | `registros_atipicos.csv`, `atipicos_codigos.csv`, `atipicos_deteccion.csv` | `serie` |
| Influencia de cada producto y año | `influencia.csv` | `indices` |

Los cuadros de la sección 7.1.1 de [`indices_2012_2026.md`](indices_2012_2026.md) usan las tablas de `contraste/`.

Las columnas de cada tabla están en [`diccionario_datos.md`](diccionario_datos.md) y las referencias bibliográficas, en [`METODOLOGIA_IVU.md`](../METODOLOGIA_IVU.md).

## 5. Verificación

- `make test` comprueba el código con datos sintéticos, los ejemplos del manual del FMI y las tablas publicadas. También corre en GitHub con cada cambio.
- `make replica` recalcula la respuesta principal y el valor deflactado de cada grupo con un programa que no comparte código con el proyecto.
- [`auditoria.md`](auditoria.md) reúne los hallazgos y lo que falta.
