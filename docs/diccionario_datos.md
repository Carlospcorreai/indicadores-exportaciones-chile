# Diccionario de datos

Tres grupos de tablas: la base limpia, que se construye en tu equipo y no se publica; las tablas agregadas del informe, en `informe/datos/`, y las del contraste de los concentrados, en `contraste/`.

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

Montos en US$ corrientes, salvo el valor deflactado. `SHA256SUMS` permite comprobar que una nueva corrida da los mismos archivos. El programa o la consulta que produce cada tabla está en [`replicacion.md`](replicacion.md).

La columna `variante` dice con qué criterio se calculó cada fila. Las dos más usadas:

- `principal`: sin los registros atípicos de la sección 7.1 de `METODOLOGIA_IVU.md`.
- `con todos los registros`: el cálculo anterior a esa regla.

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
| `variante` | `principal`, `con todos los registros` o `comparación directa`, que compara 2012 con 2025 sin encadenar |
| `subindice` | Grupo de productos |
| `anio` | Año que se compara con el anterior. En la comparación directa, con 2012 |
| `fob_anterior`, `fob_actual` | Valor en cada año, en los mismos meses |
| `variacion` | Diferencia entre ambos. Es la suma de las seis columnas siguientes |
| `valor_unitario` | Efecto valor unitario |
| `cantidad` | Efecto cantidad |
| `nuevos_discontinuados` | Códigos exportados en uno solo de los dos años |
| `sin_celda_comparable` | Código presente en ambos años, sin par en el mismo país y mes |
| `registros_atipicos` | Cambio en el valor de los registros atípicos, que no entran a las columnas anteriores |
| `no_descomponible` | Servicios, bienes únicos y registros sin cantidad válida |
| `cobertura_anterior`, `cobertura_actual` | Parte del valor de bienes en celdas comparables |

### `indices.csv`

| Columna | Descripción |
|---|---|
| `variante` | `principal`, `con todos los registros` o `sin celdas atípicas`, que además quita las celdas con cambios extremos entre años |
| `subindice`, `anio` | Grupo de productos y año |
| `parcial` | Verdadero si el año está incompleto |
| `marcado` | Verdadero si Laspeyres y Paasche difieren más de 5% |
| `laspeyres`, `paasche`, `fisher` | Índices de valor unitario respecto del año anterior |
| `tornqvist`, `montgomery_vartia` | Índices de valor unitario con otras fórmulas, respecto del año anterior. Montgomery–Vartia corresponde a la descomposición en dólares |
| `indice_cantidad` | Índice de cantidad respecto del año anterior |
| `ivu_encadenado`, `cantidad_encadenada` | Índices con 2012 = 100 |

### `variantes.csv`

| Columna | Descripción |
|---|---|
| `subindice`, `tramo` | Grupo de productos y años comparados |
| `variante` | Criterio que cambia respecto del cálculo principal |
| `efecto_valor_unitario`, `efecto_cantidad` | Efectos en US$ |
| `ivu`, `cantidad` | Índices de Fisher acumulados en el tramo, con 1 al inicio |
| `misma_lectura` | Verdadero si se mantienen el signo de cada efecto y cuál es mayor. Vacío si falta algún año |

### `influencia.csv`

Resultado 2012–2025 al quitar un producto o un año a la vez.

| Columna | Descripción |
|---|---|
| `subindice` | Grupo de productos |
| `tipo` | `producto` o `año` |
| `excluido` | Producto del tablero o año que se quita |
| `efecto_valor_unitario`, `efecto_cantidad` | Efectos en US$ sin ese elemento |
| `ivu`, `cantidad` | Índices de Fisher acumulados sin ese elemento, con 2012 = 1 |
| `misma_lectura` | Verdadero si se mantienen el signo de cada efecto y cuál es mayor |

### `directa.csv`

| Columna | Descripción |
|---|---|
| `variante` | `principal` o `con todos los registros` |
| `subindice` | Grupo de productos |
| `ivu_encadenado`, `ivu_directo` | Índice de 2025 (2012 = 1) por cada camino |
| `distancia` | Encadenado respecto del directo, menos 1 |
| `laspeyres_paasche_directo` | Laspeyres dividido por Paasche en la comparación directa |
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

### `registros_atipicos.csv`

Todas las exportaciones según la regla de registros atípicos (`METODOLOGIA_IVU.md`, sección 7.1). La suma de cada año es el total exportado.

| Columna | Descripción |
|---|---|
| `anio`, `grupo` | Año y grupo de productos |
| `resultado` | Condición que cumple el registro (`valor unitario`, `neto mayor que el bruto` o `ajuste de valor`), `dentro de los límites`, `menos registros que el mínimo` o `no evaluable` |
| `lado` | Si el valor unitario queda sobre o bajo la mediana de su producto. Vacío si el registro no es atípico |
| `dato_alternativo` | Dato que devuelve el registro a los límites: `valor original`, `peso bruto` o `ninguno`. Vacío si no es atípico |
| `registros`, `fob_usd` | Registros y valor exportado |

### `atipicos_codigos.csv`

| Columna | Descripción |
|---|---|
| `codigo`, `categoria` | Código arancelario y categoría del clasificador de Aduanas |
| `registros`, `fob_usd` | Registros evaluables y su valor, 2012–2026 |
| `registros_atipicos`, `fob_atipico_usd` | Registros atípicos y su valor |

### `atipicos_deteccion.csv`

Parte de los registros normales que la regla marcaría si su cantidad tuviera un error.

| Columna | Descripción |
|---|---|
| `grupo` | Cobre, No cobre o Total |
| `factor` | Tamaño del error: la cantidad se multiplica o se divide por este número |
| `valor_si_se_multiplica`, `valor_si_se_divide` | Parte del valor que quedaría marcada |
| `registros_si_se_multiplica`, `registros_si_se_divide` | Parte de los registros que quedaría marcada |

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
| `variante` | `principal` o `con todos los registros` |
| `fob_anterior`, `fob_actual` | Valor en cada año, V(t−1) y V(t) |
| `suma_laspeyres` | Suma de V(t−1) × r, con r como relativo de valor unitario |
| `suma_paasche` | Suma de V(t) / r |

### `valor_deflactado.csv`

Valor FOB de cada grupo y producto, y el mismo valor dividido por su índice de valor unitario (`METODOLOGIA_IVU.md`, sección 13).

| Columna | Descripción |
|---|---|
| `variante` | `principal` o `con todos los registros` |
| `nivel` | `grupo` (Total, Total cobre y No cobre) o `producto` |
| `nombre` | Grupo, como en `indices.csv`, o producto, como en `tablero_fob.csv` |
| `anio`, `meses` | Año y meses incluidos |
| `fob_usd` | Valor exportado, en US$ corrientes |
| `ivu` | Índice de valor unitario, 2012 = 100. Vacío si el producto no tiene celdas comparables, y desde el primer año en que le faltan |
| `fob_deflactado_usd` | `fob_usd` × 100 / `ivu`: el valor exportado con los valores unitarios de 2012 |
| `variacion_fob`, `variacion_deflactada` | Cambio de cada valor respecto del año anterior. En el último año, respecto de los mismos meses |
| `cobertura` | Parte del valor en celdas comparables, la menor de los dos años. Considera solo los productos que tienen índice, así que en los grupos supera un poco a la de `descomposicion.csv` |
| `laspeyres_paasche` | Laspeyres dividido por Paasche, respecto del año anterior. Lejos de 1, el índice es menos confiable |

### `cobre_mensual.csv`

Valor unitario mensual del cobre refinado y de los concentrados frente al precio internacional del Banco Mundial. Es un control de los datos y no entra al cálculo de los índices. Las reglas están en `METODOLOGIA_IVU.md`, sección 9.

| Columna | Descripción |
|---|---|
| `anio`, `mes`, `producto` | Mes de embarque, y cobre refinado o concentrados |
| `fob_usd` | Valor FOB con los ajustes de precio que ya registró Aduanas, sin registros atípicos |
| `peso_neto_t`, `peso_bruto_t` | Toneladas netas y brutas, sin registros atípicos. En concentrados es peso del mineral |
| `registros_atipicos`, `fob_atipico_usd`, `peso_neto_atipico_t` | Registros atípicos del mes, con su valor y sus toneladas netas |
| `valor_unitario` | US$ por tonelada neta |
| `precio_internacional` | Precio mensual del cobre, US$ por tonelada |
| `diferencia` | Valor unitario dividido por el precio y por la relación habitual del año, menos 1 |
| `diferencia_con_todos` | La misma diferencia con todos los registros |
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

## 3. Contraste de los concentrados: `contraste/`

Datos de la sección 7.1.1 de [`indices_2012_2026.md`](indices_2012_2026.md), que el informe cita en su contraste externo. `cochilco.csv` y `banco_central.csv` se transcribieron de los PDF y `make concentrados` calcula las otras dos. Los índices tienen base 2013 = 100. Los índices y las partes excluyen los registros atípicos; los totales de valor y peso los incluyen.

### `cochilco.csv`

| Columna | Descripción |
|---|---|
| `anio` | Año |
| `cobre_fino_kt` | Cobre fino exportado en concentrados, en miles de toneladas |
| `publicacion`, `cuadro` | Publicación de Cochilco y cuadro de donde viene la cifra |
| `enlace`, `sha256` | Dirección del PDF y su huella |

### `banco_central.csv`

Cantidad de concentrado de cobre que publica el Banco Central en sus *Indicadores de Comercio Exterior*. De 2013 a 2019 es el total revisado que trae el informe del año siguiente; la de 2020 suma los cuatro trimestres de su propio informe.

| Columna | Descripción |
|---|---|
| `anio` | Año |
| `cantidad_t` | Cantidad exportada, en toneladas. El informe no precisa si son de mineral o de cobre fino |
| `publicacion`, `cuadro` | Informe y cuadro de donde viene la cifra |
| `enlace`, `sha256` | Dirección del PDF y su huella |

### `concentrados.csv`

`min` y `max` son los dos extremos del traspaso del cambio de precio al valor: el estimado y uno completo.

| Columna | Descripción |
|---|---|
| `anio` | Año |
| `fob_usd` | Valor exportado |
| `peso_neto_t`, `peso_bruto_t` | Peso en toneladas |
| `parte_seca` | Parte del peso bruto en registros con un neto menor que 96% del bruto |
| `neto_bruto_seco` | Neto sobre bruto en esos registros |
| `cobre_fino_t` | Cobre fino según Cochilco, en toneladas |
| `ley` | Cobre fino sobre peso bruto |
| `parte_sin_ajuste` | Parte del valor que conserva el FOB declarado al exportar |
| `alza_definitivo_min`, `alza_definitivo_max` | Aumento del valor con el precio definitivo estimado |
| `alza_oficial` | Diferencia de la tabla anual de Aduanas con el archivo. En 2025 es cero, porque esa tabla todavía no trae revisiones |
| `ivu_proyecto` | Índice de valor unitario de este proyecto, con peso neto |
| `ivu_bruto` | Con peso bruto |
| `ivu_bruto_sin_pais`, `ivu_bruto_puerto` | Con peso bruto y celdas sin separar por país, o por región y puerto de embarque en vez de país |
| `ivu_definitivo_min`, `ivu_definitivo_max` | Con peso bruto y precio definitivo estimado |
| `ivu_fino_min`, `ivu_fino_max` | Lo anterior, por tonelada de cobre fino |
| `ivu_banco_central`, `valor_banco_central` | Índices de precio y de valor del Banco Central |
| `cantidad_banco_central` | Cantidad implícita: valor sobre precio |

### `reparto.csv`

Una fila por año final y traspaso. Las partes están en logaritmos y suman la distancia.

| Columna | Descripción |
|---|---|
| `hasta` | Último año de la comparación, que parte en 2013 |
| `traspaso` | Parte del cambio de precio que pasa al valor |
| `distancia` | Logaritmo del índice del Banco Central sobre el del proyecto |
| `peso`, `precio_definitivo`, `ley` | Parte que corresponde a cada diferencia de medición |
| `sin_causa` | Lo que queda sin causa establecida |
