# Plan: indicadores de exportaciones de Chile con datos de Aduanas

Autor: Carlos Correa Iñiguez. Repositorio: https://github.com/Carlospcorreai/indicadores-exportaciones-chile

## Contexto

Se necesita un proceso reproducible que descargue, limpie y valide las operaciones de salida de Aduanas y calcule indicadores actualizables cada mes. Servirá para investigación y como pieza de portafolio.

**Decisiones tomadas**

| Tema | Decisión |
|---|---|
| Pregunta principal | ¿Cuánto del crecimiento exportador se debe a precio y cuánto a cantidad, en cobre y no cobre? |
| Período y foco | 2012 a 2026 (2026 hasta noviembre), todo el país. Piloto: 2024 |
| Salida | Informe web en Quarto, además de la base en Parquet y DuckDB |
| Ejecución | Mac, con un comando, y revisión de la validación antes de publicar |

## 1. Preguntas de investigación propuestas

| Pregunta | Indicadores | Período | Método | Limitación principal |
|---|---|---|---|---|
| **1. Precio y cantidad, cobre y no cobre (elegida)** | FOB, peso, valor unitario, efectos precio y cantidad | 2012–2026 | LMDI e índice de Fisher | El valor unitario no es un precio de mercado |
| 2. Diversificación de la canasta | HHI y participaciones, con y sin cobre | 2012–2026 | HHI anual | Cambios del código arancelario |
| 3. Dependencia de China | Participación y HHI por producto y región | 2012–2026 | Participaciones comparadas | El destino declarado puede no ser el final |
| 4. Diferencias entre regiones | FOB por región y producto | 2018–2026 | Contribuciones al crecimiento | Ñuble corta la serie; código 20 y vacíos |
| 5. Productos y destinos nuevos | Altas y bajas producto-destino | 2012–2026 | Margen extensivo e intensivo | Recodificaciones que parecen productos nuevos |

Las preguntas 2 a 5 quedan como extensiones. Sus indicadores básicos se calculan en la base, pero no se interpretan en el informe.

## 2. Hallazgos verificados

Leí completos los 25 archivos anuales, en memoria y sin guardarlos.

**Formato**
- Cada archivo pesa cerca de 5 MB comprimido y unos 25 MB en CSV. Los 15 años elegidos suman unos 97 MB de descarga, porque el de 2024 se publica sin comprimir.
- Separador `;`, coma decimal, 19 columnas, encabezado en todos los años. No apareció ningún carácter que impida leerlos como UTF-8.
- Hay dos esquemas. En 2012–2020 el valor ajustado se llama `FOB_US_IVV` y cambia el orden de las columnas; en 2021–2026 se llama `FOBUS_AJUSTADO_IVV`. Hay que leer por nombre, nunca por posición.
- `bsdtar`, incluido en macOS, abre los `.rar` y los `.zip`.

**Qué representa cada fila**
- Es un grupo agregado, no un documento ni un ítem. Ninguna combinación de las 15 dimensiones se repite dentro de un año, y no hay filas duplicadas.
- No existe identificador de documento ni de exportador. Se descartan los indicadores por empresa.
- Sin número de documento tampoco se pueden rastrear anulaciones o modificaciones individuales.

**Valores**
- `FOBUS_AJUSTADO_IVV` es el campo correcto para sumar. Con el filtro de 13 tipos de operación reproduce el total oficial de Aduanas:

| Año | Archivo (US$ MM) | Tabla oficial (US$ MM) | Diferencia |
|---|---|---|---|
| 2012–2016 | 78.880 a 61.845 | 78.880 a 61.850 | menos de 0,01% |
| 2017 | 68.147,9 | 68.200,6 | −0,08% |
| 2018 | 76.076,7 | 76.162,6 | −0,11% |
| 2019 | 71.182,2 | 70.516,1 | +0,94% |
| 2020 | 68.903,0 | 71.285,3 | **−3,34%** |
| 2021 | 92.155,2 | 93.453,8 | −1,39% |
| 2022 | 98.006,2 | 99.223,7 | −1,23% |
| 2023 | 96.704,5 | 95.539,7 | +1,22% |
| 2024 | 101.814,7 | 101.814,7 mensual; 101.350,2 multianual | 0; +0,46% |
| 2025 | 108.073,3 | 108.073,3 | 0 |
| 2026 (ene–nov) | 123.065,9 | 123.066,1 | −0,2 MM |

- Aduanas tiene dos cifras oficiales para 2024: la tabla mensual y la multianual, que es menor.
- En 2024, los registros sin peso suman US$ 2.872 MM, lo mismo que las exportaciones de servicios (tipos 202 y 203).
- La modalidad "bajo condición", con precio sujeto a ajuste, concentra US$ 62.785 MM de los US$ 101.815 MM de 2024.
- Hay entre 61 y 497 filas al año con valor ajustado negativo. En 2024 suman −US$ 2,5 MM.
- Hay pocas filas sin código arancelario: 90 en 2012, 1 en 2013 y 3 en 2017.
- Los archivos 2012–2018 solo traen tipos de exportación. Desde 2019 incluyen también reexportaciones y salidas temporales.

**Clasificación y uso**
- Aduanas publica clasificadores de productos para los aranceles 2012, 2017 y 2022. Revisé los de 2012 y 2022: separan "Cobre", "Minerales de cobre y sus concentrados" y "Litio" por código de 8 dígitos.
- Las condiciones de uso del sitio reservan todos los derechos a Aduanas. No encontré una licencia de datos abiertos.

## 3. Supuestos por confirmar

| Supuesto | Se confirma en |
|---|---|
| Las diferencias de 2017–2024 se deben a revisiones posteriores de Aduanas que no llegaron a los archivos | Parcialmente: es verosímil en cobre, litio, celulosa y fruta, pero en 2019 la diferencia viene de semillas (`docs/hallazgos_fase1.md`, sección 3). Conciliado por código en `docs/conciliacion.md` |
| El ajuste IVV se registra en el mes de la exportación original y no en el del informe | Confirmado en la fase 1 |
| El clasificador 2017 tiene la misma estructura que los de 2012 y 2022 | Confirmado en la fase 1 |
| Los cambios del arancel se concentran en 2016–2017 y 2021–2022 | Descartado en la fase 1: también cambió en 2020, con efecto en litio |
| `CANTIDAD_MERCANCIA` es comparable entre años dentro de un mismo código y unidad, y mide peso neto cuando la unidad es kilo | Confirmado en el piloto: el neto supera al bruto en 0,015% del valor. Falta revisar los demás años |
| Ninguna de las 19 columnas trae peso neto | Confirmado, pero `CANTIDAD_MERCANCIA` lo entrega con la unidad 6 (kilo neto), entre 91% y 97% del valor |
| El cruce de código, país y mes conserva cobertura suficiente entre años | Confirmado en el piloto: 90,9% del valor de bienes de 2024 y 86,1% en no cobre |

## 4. Arquitectura

**Stack:** Python 3.13 con `uv` (versiones fijadas en `uv.lock`), DuckDB, Parquet, pytest, Quarto y `make`. DuckDB basta de sobra para unos 4,6 millones de filas y permite dejar cada indicador como SQL legible. `uv` instala su propio Python 3.13. No se usa el Python 3.15 del sistema, para no depender de su compatibilidad con las librerías.

```
indicadores-exportaciones-chile/
├── README.md  Makefile  pyproject.toml  uv.lock  .gitignore
├── config/        parametros.toml (años, tipos de operación, tolerancias, IVU), fuentes.toml, esquemas.toml
├── data/          crudos/  limpios/  indicadores/     (crudos y limpios fuera de git)
├── manifest/      descargas.csv (año, URL, nombre, fecha, bytes, SHA-256, Last-Modified)
├── src/expochile/ configuracion.py  enlaces.py  descarga.py  esquemas.py  limpieza.py  referencias.py  indicadores.py  validacion.py  cli.py
├── sql/           un archivo por indicador
├── tests/         pruebas con datos sintéticos
├── docs/          resultados por fase, diccionario_datos.md, validacion.md, conciliacion.md
└── informe/       informe.qmd, datos/ (tablas agregadas con SHA-256), graficos/
```

**Comandos:** `make all` ejecuta todo y `make actualizar` hace el ciclo mensual. El README describe los demás.

**Actualización sin duplicados**
1. Leer los enlaces desde la página de Aduanas, sin suponer nombres.
2. Consultar los encabezados del sitio y descargar solo lo que cambió. Calcular el SHA-256.
3. Si cambió, guardar el archivo nuevo junto al anterior y registrarlo en el manifiesto.
4. Reemplazar completa la partición de ese año, nunca agregar filas.

## 5. Modelo de datos

| Tabla | Contenido |
|---|---|
| `salidas` (Parquet por año) | Las 19 columnas con nombres unificados, tipos corregidos y SHA-256 de origen. Conserva todos los tipos de operación |
| `exportaciones` (vista) | `salidas` con los 13 tipos de operación oficiales |
| `dim_*` | Países, regiones, aduanas, vías, puertos, unidades y tipos de operación, desde `tablas_de_codigos_v2_0.xlsx` |
| `dim_producto` | Código de 8 dígitos por versión del arancel, con el clasificador oficial |
| `oficial_*` | Tablas de Aduanas por código (monto y peso), solo para validar |
| `ind_*` | Una tabla por indicador, en Parquet y CSV |

**Reglas de limpieza**
- Los códigos se guardan como texto, para no perder ceros iniciales.
- Los vacíos quedan como nulos y se agrupan en "Sin información". No se imputan.
- Los valores negativos se conservan en los totales.
- Ningún registro se elimina en silencio: cada regla informa filas y monto afectados.

## 6. Ficha de indicadores

Filtro común: 13 tipos de operación. V = `FOBUS_AJUSTADO_IVV` (US$). Para el peso exportado se usa `PESO_BRUTO_KG`. Para valores unitarios e índices, Q es el peso neto si existe, luego `CANTIDAD_MERCANCIA` con unidad única y, como respaldo identificado, `PESO_BRUTO_KG` (manual del FMI, §5.12).

| Indicador | Fórmula | Limitación | Pregunta |
|---|---|---|---|
| Valor y peso | ΣV y Σ`PESO_BRUTO_KG`, mensual y acumulado | Meses recientes provisorios | 1 |
| Variación a 12 meses | V(t) / V(t−12) − 1 | 2026 solo contra ene–nov 2025 | 1 |
| Valor unitario | ΣV / ΣQ por código, país y mes | Mezcla de calidades; peso bruto solo como respaldo | 1 |
| Cobre y no cobre | Categorías oficiales "Cobre" y "Minerales de cobre y sus concentrados" | El alambre de cobre se informa aparte | 1 |
| **Efecto valor unitario** (aproxima el efecto precio) | Σ L(V₁,V₀) · ln(p₁/p₀), con p = V/Q | Solo celdas presentes en ambos años | 1 |
| **Efecto cantidad** | Σ L(V₁,V₀) · ln(Q₁/Q₀) | Igual que el anterior | 1 |
| Índices de valor unitario (IVU) y de cantidad | Fisher: √(Laspeyres × Paasche), con relativos de valor unitario ponderados por valor FOB, comparando cada mes con el mismo mes del año anterior y encadenado por año | No es un índice de precios; la deriva se revisa | 1 |
| IVU mensual | Fisher a 12 meses y de año móvil | No se encadena mes a mes | 1 |
| Ranking y participación | Vᵢ / ΣV por producto, país, región, aduana y vía | Región 20, 0 y vacía van aparte | 2, 3 y 4 |
| Concentración | HHI = Σ sᵢ² | Depende del nivel arancelario | 2 y 3 |
| Nuevos y discontinuados | Código-destino con V>0 en un solo año | Sensible a recodificaciones | 5 |

L(a,b) = (a−b) / (ln a − ln b), y L(a,a) = a.

**No se pueden calcular:** indicadores por empresa, número de embarques, tamaño de envío y precios contractuales.

## 7. Metodología de la pregunta principal

Los IVU siguen el *Export and Import Price Index Manual* del FMI (2009). El detalle, las citas por párrafo y las diferencias con la versión anterior de este plan están en `METODOLOGIA_IVU.md`. Carlos aprobó estos cambios el 22 de diciembre de 2026.

1. **Unidad de cálculo:** código de 8 dígitos, país de destino y mes. Se compara cada mes con el mismo mes del año anterior y se agrega por año. Los cátodos de cobre se calculan sin separar por país.
2. **Partes de la variación total:** valor unitario, cantidad, productos nuevos o discontinuados, celdas sin par comparable y **no descomponible** (servicios, bienes únicos o muy diferenciados, y registros sin cantidad válida o con valor neto no positivo). Deben sumar exactamente la variación observada.
3. **Cambios de arancel (2016–2017, 2019–2020 y 2021–2022):** se agrupan los códigos vinculados en familias comparables, con tablas de correspondencia oficiales. Lo que no se pueda vincular se informa como tal.
4. **Homogeneidad:** los productos se clasifican en utilizables, con reserva y no utilizables según la dispersión de sus valores unitarios. Los criterios se fijaron en el piloto.
5. **Sensibilidad:** 17 variantes que cambian un criterio a la vez, entre ellas 6 dígitos, sin separar por país, año completo, peso bruto, sin el grupo B (productos con reserva), otras reglas de atípicos, precio internacional del cobre y otra fórmula.
6. **Registros atípicos:** los registros con un valor unitario, un peso o un ajuste fuera de límites fijos salen del cálculo principal. Su monto queda en una parte propia de la descomposición y el resultado con todos los registros se muestra al lado. Las celdas con variaciones extremas entre años son una prueba aparte.
7. **Control:** cobertura, distancia entre Laspeyres y Paasche, comparación del índice encadenado con el directo, otras fórmulas e influencia de cada producto y año.

**Limitaciones que irán en el informe**
- El valor unitario mezcla precio y composición. El manual del FMI prefiere las encuestas de precios a empresas, que aquí no están disponibles.
- En concentrados de cobre, la cantidad puede incluir humedad y no refleja la ley. Un cambio de ley aparece como efecto valor unitario.
- Los precios "bajo condición" se ajustan después, así que los últimos meses son provisorios.
- La descomposición es contable, no causal.

## 8. Fases

| Fase | Trabajo | Criterio de término |
|---|---|---|
| **0. Base (terminada)** | Instalar `uv`, crear estructura, git local y configuración | `make test` corre en limpio |
| **1. Descarga y referencias (terminada)** | Enlaces, manifiesto, `esquemas.toml` con las 19 columnas, códigos, clasificadores y tablas oficiales | 15 archivos anuales y 67 de referencia con SHA-256; una segunda ejecución no descarga nada |
| **2. Piloto 2024 (terminada)** | Limpieza, indicadores y validación. Se agregan los datos de 2023 para probar el IVU y fijar cantidad, umbrales y cobertura | Criterios del IVU fijados; diferencia de hasta US$ 1 por código y mes contra la tabla mensual oficial, o explicada |
| **3. Serie 2012–2026 (terminada)** | Dos esquemas, familias arancelarias y conciliación anual | Todas las diferencias documentadas, incluido el −3,34% de 2020 |
| **4. Valor unitario y cantidad (terminada)** | Fisher, LMDI y sensibilidad según `METODOLOGIA_IVU.md` | Las partes suman la variación total en cada año |
| **5. Informe y documentos (terminada)** | Informe Quarto, README y metodología | `make all` reproduce todo desde cero |
| **6. Publicación (publicada)** | Revisión final y GitHub Pages | Tu autorización explícita antes de subir algo |

El piloto está en `docs/piloto_2024.md`. La serie está en `docs/serie_2012_2026.md`. Los índices están en `docs/indices_2012_2026.md`. El informe se compone con `make informe`. El informe publicado está en https://carlospcorreai.github.io/indicadores-exportaciones-chile/

## 9. Validación y reproducibilidad

**Pruebas automáticas (pytest)**
- Lectura de ambos esquemas, coma decimal, ceros iniciales y vacíos.
- Unicidad de las 15 dimensiones por año y meses esperados completos.
- Códigos sin descripción en las tablas de Aduanas.
- Actualización repetida: mismas filas y mismos totales.
- Fisher contra las tablas 6.2, 23.14 y 23.16 del manual del FMI, y LMDI contra ejemplos resueltos a mano.

**Contraste con cifras oficiales**
- Monto y peso por código contra las tablas de Aduanas "Exportación por Código Arancelario": por mes desde 2014, y solo por año en 2012 y 2013.
- Cobre y litio contra "Exportación por Productos".
- Total y cobre contra el Banco Central, como referencia externa. Para 2025 publicó US$ 107.004 MM (Boletín Estadístico del 7 de enero de 2026) y luego US$ 110.363 MM (Anuario de Balanza de Pagos 2025), frente a US$ 108.073 MM aquí. Atribuye la revisión a los informes de variación de valor y a sus estimaciones del precio del cobre.
- IVU contra el índice de valor unitario de exportaciones del Banco Central, y cátodos contra el precio internacional del cobre.
- Las diferencias se publican en `docs/validacion.md`. No se ajustan datos para que calcen.

**Prueba de punta a punta:** clonar en una carpeta vacía, ejecutar `make all` y comparar los SHA-256 de los CSV de indicadores con los publicados.

**Límite de reproducibilidad:** Aduanas reemplaza archivos en su sitio. Si un SHA-256 no coincide con el manifiesto, el proceso avisa y no mezcla versiones. El informe indicará la fecha de corte de los datos.

## 10. Presentación para portafolio

**README:** problema, datos, método, resultados, limitaciones y cómo ejecutarlo.

**Informe, con cinco gráficos** (título, unidades y fuente en cada uno):
1. Exportaciones de cobre y no cobre, 2012–2026.
2. Variación anual separada en valor unitario, cantidad y otros.
3. Índices de valor unitario y cantidad del cobre.
4. Los mismos índices para no cobre.
5. Productos no cobre que más aportan a cada efecto.

**Qué se publica:** código, manifiesto, documentos, indicadores agregados y datos sintéticos de prueba.
**Qué no se publica por ahora:** archivos originales ni base limpia, porque el sitio reserva derechos, ni una muestra real. Aduanas confirmó por OIRS, el 31 de diciembre de 2026, que la muestra se puede incluir. Falta decidir si se agrega.

## 11. Riesgos

| Riesgo | Respuesta |
|---|---|
| Cambian los enlaces, nombres o columnas | Leer enlaces desde la página y detener el proceso ante un esquema desconocido |
| Los archivos de 2018–2025 no incorporan los ajustes tardíos: el segundo semestre queda con valores provisorios | Conciliar por código y mes; mostrar cuánto cambia la conclusión. Afecta al cobre (sobre todo en 2020), al litio (2023) y al eslabón 2017–2018 |
| El cambio de arancel genera efectos falsos | Familias comparables y prueba a 6 dígitos |
| El valor unitario refleja mezcla y no precio | Celdas por país y mes, prueba de homogeneidad y lenguaje prudente |
| El cruce por país y mes deja muchas celdas sin par | El piloto supera el mínimo de 80%, así que se mantiene el mes. El piloto se detiene si no lo cumple; `make serie` avisa qué eslabones quedan bajo el mínimo |
| Pocos registros con valores inverosímiles distorsionan el índice de no cobre | Excluirlos del cálculo de precio y cantidad con una regla fija, mostrar su monto y publicar también el resultado con todos |

## 12. Decisiones pendientes

Banco Central: sus condiciones permiten publicar y adaptar los datos citando la fuente, y piden estar registrado para utilizarlos. El autor ya está registrado (23 de diciembre de 2026), así que el contraste se mantiene.

No bloquean el avance:
- Consulta a OIRS sobre la reutilización de los datos: enviada el 24 de diciembre de 2026 y respondida el 31 (`docs/replicacion.md`, sección 1). La base y los archivos originales siguen sin publicarse.

## 13. Decisiones tomadas

- **Pregunta principal:** cuánto del crecimiento exportador se debe a precio y cuánto a cantidad, en cobre y no cobre.
- **Período y foco:** 2012 a 2026, todo el país.
- **Salida:** informe web reproducible en Quarto.
- **Ejecución:** en tu Mac, con un comando.
- **Metodología de los IVU:** según el manual del FMI, como se detalla en `METODOLOGIA_IVU.md`. Aprobada el 22 de diciembre de 2026. La agregación entre productos se pondera por valor FOB.
- **Fases 0, 1 y 2:** aprobadas y terminadas el 22 de diciembre de 2026.
- **Fase 3:** aprobada y terminada el 23 de diciembre de 2026.
- **Fase 4:** aprobada y terminada el 23 de diciembre de 2026. La respuesta principal cubre 2012–2025; 2025–2026 va aparte y es provisorio. Las series del Banco Mundial y del Banco Central se usan solo como contraste.
- **Fase 5:** aprobada y terminada el 23 de diciembre de 2026. Los gráficos usan `matplotlib` y el contraste con el Banco Central va en el informe, con la atribución que exigen sus condiciones.
- **Publicación:** repositorio público, código con licencia MIT y Carlos Correa Iñiguez como autor. Aprobada y realizada el 23 de diciembre de 2026.
- **Derechos de autor:** pedidos el 23 de diciembre de 2026, por si la metodología se publica más adelante. Los textos, las figuras y las tablas tienen los derechos reservados; el código sigue con licencia MIT (`README.md`, "Licencia y derechos de autor").
- **Tablero:** pedido el 23 de diciembre de 2026. Muestra el valor nominal deflactado por el IVU, con filtro por producto y comparación con el Banco Central y el Banco Mundial.
- **Valor deflactado:** pedido el 23 de diciembre de 2026. Los resultados se muestran en dólares FOB y deflactados por el índice de valor unitario, sin un índice de precios externo (`METODOLOGIA_IVU.md`, sección 13).
- **Precio internacional del cobre:** pedido el 23 de diciembre de 2026. El tablero compara el valor unitario mensual con el precio del Banco Mundial y explica los meses con mayor diferencia. El registro anómalo de septiembre de 2013 se mantuvo hasta la regla de registros atípicos, que lo excluye.
- **Registros atípicos y auditoría:** pedidos el 23 de diciembre de 2026, con la serie ya publicada. La regla se fijó y se guardó en el historial antes de calcular su efecto (`METODOLOGIA_IVU.md`, sección 7.4). La auditoría está en `docs/auditoria.md`.
- **Criterios del IVU:** fijados antes de calcular el índice (`METODOLOGIA_IVU.md`, sección 11).
- **Ajustes tardíos:** el archivo es el cálculo principal y las cifras oficiales revisadas son la sensibilidad (por código y mes en 2018–2021, por código y año en 2022–2024). Si difieren más de 1 punto, se muestran ambas. Aprobado el 23 de diciembre de 2026.
- **Frecuencia:** trimestres para no cobre en 2012–2013 y 2013–2014, con el cálculo mensual como sensibilidad. El cobre es mensual. Aprobado el 23 de diciembre de 2026. Con la regla de registros atípicos, el mismo criterio de cobertura lleva los trimestres hasta 2016–2017.
- **Familias arancelarias:** la prueba del grupo A se aplica solo a las familias que mezclan varios códigos antiguos con varios nuevos. Aprobado el 23 de diciembre de 2026.
- **Registros inverosímiles:** la cifra oficial es la principal y al lado se muestra el total sin los registros marcados. Aprobado el 23 de diciembre de 2026.
- **No cobre:** se muestra siempre con y sin atípicos, y con el litio como subíndice propio. Aprobado el 23 de diciembre de 2026.

## 14. Preguntas pendientes

**Por resolver con los datos**
1. ¿Cuánto cambia el efecto valor unitario de 2025 cuando Aduanas publique sus cifras revisadas? El archivo de 2025 ya no se actualiza de forma periódica, así que la revisión vendría de sus tablas oficiales o de una entrega aparte (`docs/hallazgos_fase1.md`, sección 3).

2. ¿Por qué el índice de precios de los concentrados del Banco Central sube más que el valor unitario de Aduanas entre 2013 y 2025 (65% frente a 26%)?

**Por decidir antes de enviar a una revista**

Están en `docs/auditoria.md`, sección 5.

## 15. Próximo paso

Cuando Aduanas publique un mes nuevo: ejecutar `make actualizar`, revisar el informe y publicarlo con `make publicar`.

Estado al 23 de diciembre de 2026: metodología de los IVU aprobada; fases 0 a 5 terminadas e informe publicado (fase 6). Los datos de Aduanas están en `data/`, fuera de git.
