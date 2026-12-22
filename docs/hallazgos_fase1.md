# Hallazgos de la fase 1

Archivos descargados el 22 de diciembre de 2026 (15 anuales y 67 de referencia). El detalle de cada uno, con su SHA-256, está en `manifest/descargas.csv`. Salvo indicación contraria, las cifras usan los 13 tipos de operación de exportación. Provienen de consultas exploratorias; la fase 2 las recalcula con código del proyecto.

## 1. Peso neto

Ninguna de las 19 columnas se llama peso neto. Sin embargo, `CANTIDAD_MERCANCIA` lo entrega cuando `COD_UNIDAD_MEDIDA` es 6, que la tabla de Aduanas define como "KILO NETO".

| Medida | Resultado |
|---|---|
| Valor exportado con unidad 6 | Entre 91,3% (2015) y 96,8% (2026, enero a noviembre) |
| Razón entre kilos netos y peso bruto | Entre 0,967 y 0,989 según el año |
| Valor en filas donde el neto supera al bruto | Hasta 0,01% por año |
| Cátodos (74031100) y concentrados (26030000) | Siempre unidad 6 en los años revisados: 2012, 2016, 2023 y 2024 |

La razón es estable y menor que 1, la condición que `METODOLOGIA_IVU.md` (sección 3) pide para usar esta cantidad. Falta repetir la prueba por código en el piloto.

Los códigos con más de una unidad de medida en el mismo año suman entre 1,5% y 12,2% del valor, con los porcentajes más altos antes de 2019.

## 2. Mes del ajuste IVV

El ajuste se registra en la fila de la exportación original. `FOB_US_DUSLEG` trae el valor de la salida y `FOBUS_AJUSTADO_IVV` el valor ajustado. Dos resultados lo respaldan:

- No hay filas con valor original cero y valor ajustado distinto de cero, como ocurriría si el ajuste se anotara aparte en el mes del informe.
- En los archivos recientes, los meses finales casi no tienen ajustes, porque los informes aún no llegaban cuando se generó el archivo.

## 3. Los archivos desde 2018 no incorporan los ajustes tardíos

Porcentaje de filas con valor ajustado distinto del original, en las modalidades con precio por definir (2, 3 y 4):

| Año | Ene | Mar | Jun | Sep | Dic |
|---|---|---|---|---|---|
| 2012 | 82 | 85 | 78 | 75 | 80 |
| 2017 | 85 | 84 | 80 | 78 | 83 |
| 2018 | 84 | 81 | 79 | 37 | 6 |
| 2020 | 83 | 81 | 69 | 29 | 3 |
| 2022 | 82 | 78 | 57 | 22 | 3 |
| 2024 | 83 | 77 | 61 | 23 | 4 |
| 2025 | 84 | 79 | 63 | 22 | 2 |

Los archivos de 2012 a 2017 están ajustados en todos los meses. Los de 2018 a 2025 parecen generados al cierre de cada año y no actualizados después, por lo que el segundo semestre conserva en gran parte valores provisorios.

Las tablas oficiales por código sí incluyen revisiones posteriores:

| Años | Tabla mensual oficial | Tabla anual oficial |
|---|---|---|
| 2018 a 2021 | Difiere del archivo. En diciembre de 2020 el archivo está 10,8% por debajo | Igual a la mensual |
| 2022 a 2024 | Igual al archivo | Difiere: el archivo está −1,23%, +1,22% y +0,46% |
| 2025 | Igual al archivo | Igual al archivo |

Esto explica probablemente la mayor parte de las diferencias de 2018 a 2024. Queda por explicar mayo de 2019, donde el archivo está 7,9% por encima de la tabla oficial.

**Consecuencia para el IVU.** El efecto valor unitario puede distorsionarse, sobre todo en cobre, cuando el precio se mueve entre el embarque y la liquidación. El eslabón 2017-2018 es el más expuesto, porque compara un año ajustado con otro que lo está solo en parte.

## 4. Clasificadores de productos

El clasificador 2017 tiene las mismas ocho columnas que los de 2012 y 2022, y las mismas 73 categorías de exportación. El de 2012 parece tener 79 porque escribe seis de ellas con dos variantes de mayúsculas ("Resto no minería" y "Resto No minería"), que se unifican en la fase 2.

"Cobre", "Minerales de cobre y sus concentrados", "Litio" y "Alambres de cobre" existen en las tres versiones.

## 5. Cambios del arancel

| Entrada en vigor | Norma | Alcance |
|---|---|---|
| 1 de enero de 2017 | Decreto 514/2016 | 1.561 pares con código distinto entre 2012 y 2017 |
| Durante 2017 | Decreto 334/2017 | 7 códigos derogados. Los tres que aparecen en el archivo de 2017 suman menos de US$ 0,1 MM |
| 1 de enero de 2020 | Decreto 458/2019 | 41 pares con código distinto. Incluye el carbonato y el hidróxido de litio |
| 1 de enero de 2022 | Decreto 473/2021 | 2.849 pares con código distinto entre 2017 y 2022 |

El eslabón 2019-2020 necesita entonces familias comparables, además de 2016-2017 y 2021-2022. En 2019 solo el 0,6% del valor estaba en códigos ausentes del arancel de 2020. Los códigos de litio que se reemplazaron suman unos US$ 415 MM ese año, casi todo ese grupo.

La fecha exacta de vigencia del Decreto 334/2017 no aparece en la tabla de Aduanas; se deduce de que sus códigos ya se usan en 2017.

Las correlaciones son referenciales y a veces parciales, según advierte Aduanas. La de 2017-2022 tiene 18 filas con una explicación en vez de un código, que se conservan en la columna `nota`.

## 6. Tablas oficiales

- En las 30 tablas por código, el detalle suma el total de la propia planilla, con tolerancia de US$ 1 o 1 kilo.
- Las tablas mensuales por código y por producto empiezan en 2014. Para 2012 y 2013 solo hay cifras anuales.
- Las tablas anuales traen tres conceptos que no son códigos de 8 dígitos ("1", "3306900" y "2204.212"). Se conservan como vienen.
