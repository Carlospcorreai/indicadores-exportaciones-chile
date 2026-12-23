# Diccionario de datos

Dos grupos de tablas: la base limpia, que se construye en tu equipo y no se publica, y las tablas agregadas del informe, que están en `informe/datos/`.

## 1. Base limpia: `data/limpios/salidas/{año}.parquet`

Una fila por combinación de las 15 primeras columnas. No representa un documento ni un exportador: Aduanas entrega los datos ya agregados. Los códigos se guardan como texto para conservar los ceros iniciales, y los vacíos quedan como nulos.

| Columna | Campo de Aduanas | Descripción |
|---|---|---|
| `anio` | `PERIODO` | Año |
| `mes` | `MES` | Mes, de 1 a 12 |
| `aduana` | `COD_ADUANA_TRAMITACION` | Aduana de tramitación |
| `tipo_operacion` | `COD_TIPO_OPERACION` | Tipo de operación. Trece códigos cuentan como exportación (`config/parametros.toml`) |
| `region` | `COD_REGION_ORIGEN` | Región de origen |
| `via_transporte` | `COD_VIA_TRANSPORTE` | Vía de transporte |
| `puerto_embarque` | `COD_PUERTO_EMBARQUE` | Puerto de embarque |
| `puerto_desembarque` | `COD_PUERTO_DESEMBARQUE` | Puerto de desembarque |
| `pais` | `COD_PAIS_DESTINO` | País de destino |
| `modalidad_venta` | `COD_MODALIDAD_VENTA` | Modalidad de venta. Las modalidades 2, 3 y 4 tienen precio por definir |
| `tipo_carga` | `COD_TIPO_CARGA` | Tipo de carga |
| `codigo` | `ITEM_SA` | Código arancelario de 8 dígitos, en la versión vigente ese año |
| `unidad` | `COD_UNIDAD_MEDIDA` | Unidad de `cantidad`. La 6 es kilo neto |
| `moneda` | `MONEDA` | Moneda |
| `clausula_venta` | `CLAUSULA_VENTA` | Cláusula de venta |
| `fob_original` | `FOB_US_DUSLEG` | Valor FOB declarado al exportar, en US$ |
| `fob` | `FOBUS_AJUSTADO_IVV` o `FOB_US_IVV` | Valor FOB con el ajuste posterior de precio, en US$. Es el que se usa |
| `peso_bruto` | `PESO_BRUTO_KG` | Peso bruto, en kilos |
| `cantidad` | `CANTIDAD_MERCANCIA` | Cantidad en la unidad indicada |
| `sha256_origen` | | Huella del archivo descargado |

Las descripciones de los códigos están en `data/limpios/referencias/`, tomadas de las tablas de Aduanas.

## 2. Tablas del informe: `informe/datos/`

Montos en US$ corrientes. `SHA256SUMS` permite comprobar que una nueva corrida da los mismos archivos.

### `exportaciones.csv`

| Columna | Descripción |
|---|---|
| `anio` | Año |
| `meses` | Meses incluidos: 12, salvo el último año |
| `grupo` | Cobre, No cobre o Total |
| `fob_usd` | Valor exportado |
| `fob_mismos_meses_anio_anterior_usd` | Valor de los mismos meses del año anterior |

### `descomposicion.csv`

| Columna | Descripción |
|---|---|
| `subindice` | Grupo de productos |
| `anio` | Año que se compara con el anterior |
| `fob_anterior`, `fob_actual` | Valor en cada año, en los mismos meses |
| `variacion` | Diferencia entre ambos. Es la suma de las cinco columnas siguientes |
| `valor_unitario` | Efecto valor unitario |
| `cantidad` | Efecto cantidad |
| `nuevos_discontinuados` | Códigos exportados en uno solo de los dos años |
| `sin_celda_comparable` | Código presente en ambos años, sin par en el mismo país y mes |
| `no_descomponible` | Servicios, bienes únicos y registros sin cantidad válida |
| `cobertura_anterior`, `cobertura_actual` | Parte del valor de bienes en celdas comparables |

### `indices.csv`

| Columna | Descripción |
|---|---|
| `variante` | `principal` o `sin atípicos` |
| `subindice`, `anio` | Grupo de productos y año |
| `parcial` | Verdadero si el año está incompleto |
| `marcado` | Verdadero si Laspeyres y Paasche difieren más de 5% |
| `laspeyres`, `paasche`, `fisher` | Índices de valor unitario respecto del año anterior |
| `indice_cantidad` | Índice de cantidad respecto del año anterior |
| `ivu_encadenado`, `cantidad_encadenada` | Índices con 2012 = 100 |

### `variantes.csv`

| Columna | Descripción |
|---|---|
| `subindice`, `tramo` | Grupo de productos y años comparados |
| `variante` | Criterio que cambia respecto del cálculo principal |
| `efecto_valor_unitario`, `efecto_cantidad` | Efectos en US$ |
| `misma_lectura` | Verdadero si se mantienen el signo de cada efecto y cuál es mayor. Vacío si falta algún año |

### `directa.csv`

| Columna | Descripción |
|---|---|
| `subindice` | Grupo de productos |
| `ivu_encadenado`, `ivu_directo` | Índice de 2025 (2012 = 1) por cada camino |
| `distancia` | Encadenado respecto del directo, menos 1 |
| `publicar_ambos` | Verdadero si la distancia pasa de 5% |
| `cobertura_anterior`, `cobertura_actual` | Cobertura de la comparación directa |

### `categorias.csv`

| Columna | Descripción |
|---|---|
| `anio`, `grupo` | Año y grupo |
| `categoria` | Categoría del clasificador de Aduanas |
| `valor_unitario`, `cantidad` | Efectos en US$, en celdas comparables |

### `contrastes.csv`

Resumen de la comparación con series externas, por mes o trimestre.

| Columna | Descripción |
|---|---|
| `fuente` | Banco Mundial o Banco Central |
| `subindice`, `variante` | Índice propio que se compara |
| `periodos` | Meses o trimestres comparados |
| `correlacion` | Correlación entre ambas variaciones en 12 meses |
| `distancia_media_absoluta` | Diferencia media, en puntos porcentuales |

### `provisorios.csv`

| Columna | Descripción |
|---|---|
| `anio`, `semestre`, `grupo` | Período y grupo |
| `fob_usd` | Valor exportado |
| `fob_provisorio_usd` | Parte con precio por definir y sin ajuste todavía |

### `tablero_fob.csv`

| Columna | Descripción |
|---|---|
| `anio`, `meses` | Año y meses incluidos |
| `sector` | Sector del clasificador de Aduanas. El cobre va aparte |
| `producto` | Categoría del clasificador. El cobre se divide en refinado, concentrados y otro |
| `fob_usd` | Valor exportado |
| `fob_mismos_meses_anio_anterior_usd` | Valor de los mismos meses del año anterior |

### `tablero_sumas.csv`

Sumas de las celdas comparables. Se pueden agregar entre productos: el Fisher de cualquier grupo es la raíz de (`suma_laspeyres` / `fob_anterior`) × (`fob_actual` / `suma_paasche`).

| Columna | Descripción |
|---|---|
| `anio`, `producto` | Año que se compara con el anterior, y producto |
| `atipico` | Verdadero para las celdas marcadas como atípicas |
| `fob_anterior`, `fob_actual` | Valor en cada año, V(t−1) y V(t) |
| `suma_laspeyres` | Suma de V(t−1) × r, con r como relativo de valor unitario |
| `suma_paasche` | Suma de V(t) / r |

### `cobre_mensual.csv`

Valor unitario mensual del cobre refinado y de los concentrados frente al precio internacional del Banco Mundial. Es un control de los datos y no entra al cálculo de los índices. Las reglas están en `METODOLOGIA_IVU.md`, sección 9.

| Columna | Descripción |
|---|---|
| `anio`, `mes`, `producto` | Mes de embarque, y cobre refinado o concentrados |
| `fob_usd` | Valor FOB con los ajustes de precio que ya registró Aduanas |
| `peso_neto_t`, `peso_bruto_t` | Toneladas netas y brutas. En concentrados es peso del mineral |
| `valor_unitario` | US$ por tonelada neta |
| `precio_internacional` | Precio mensual del cobre, US$ por tonelada |
| `diferencia` | Valor unitario dividido por el precio y por la relación habitual del año, menos 1 |
| `ajuste` | Cambio del valor FOB respecto del declarado al exportar |
| `parte_sin_ajuste` | Parte del valor con precio por definir y sin ajuste registrado |
| `cambio_precio_anterior` | Precio del mes anterior dividido por el del mes, menos 1 |
| `cambio_precio_posterior` | Precio promedio de los tres meses siguientes dividido por el del mes, menos 1 |
| `registro_valor_unitario`, `registro_peso_neto_t` | Registro que más mueve el valor unitario del mes: su valor por tonelada y sus toneladas netas |
| `diferencia_sin_registro` | Diferencia del mes sin ese registro |
| `causa` | Primera causa compatible con la diferencia, o `sin identificar`. Bajo 3% dice `diferencia menor` |

### `comparables.csv`

Series anuales externas que usa el tablero. Las del Banco Central son propiedad del Banco Central de Chile (Base de Datos Estadísticos). Las del Banco Mundial vienen de Commodity Price Data, con licencia CC BY 4.0.

| Columna | Descripción |
|---|---|
| `comparable` | Producto del tablero con el que se compara |
| `fuente` | Banco Central o Banco Mundial |
| `medida` | `precio` o `valor` |
| `anio` | Año |
| `valor` | Banco Central: índice con 2018 = 100. Banco Mundial: promedio anual en la unidad de origen; el último año, si está incompleto, usa la variación entre los mismos meses |
