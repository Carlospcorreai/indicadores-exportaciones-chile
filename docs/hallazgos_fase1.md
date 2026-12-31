# Hallazgos de la fase 1

Archivos descargados el 22 de diciembre de 2026 (15 anuales y 67 de referencia). El detalle de cada uno, con su SHA-256, está en `manifest/descargas.csv`. Salvo indicación contraria, las cifras usan los 13 tipos de operación de exportación. Provienen de consultas exploratorias; la fase 2 las recalcula con código del proyecto.

## 1. Peso neto

Ninguna de las 19 columnas se llama peso neto. Sin embargo, `CANTIDAD_MERCANCIA` lo entrega cuando `COD_UNIDAD_MEDIDA` es 6, que la tabla de Aduanas define como "KILO NETO". Aduanas lo confirmó el 31 de diciembre de 2026, en respuesta a una consulta del autor: la variable es la cantidad declarada en su unidad, y el código 6 corresponde a kilos netos.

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

Un porcentaje alto significa que la mayoría de las filas **ya tiene** su valor ajustado. En enero de 2024, 83% de las filas está ajustado; en diciembre, solo 4%. Medido por valor, 95% en enero y 9% en diciembre.

Los archivos de 2012 a 2017 están ajustados en todos los meses. Los de 2018 a 2025 parecen generados al cierre de cada año y no actualizados después, por lo que el segundo semestre conserva en gran parte valores provisorios. Aduanas lo confirmó en la misma respuesta: cada publicación mensual actualiza el año en curso, y los archivos de años anteriores no se actualizan de forma periódica.

El corte calza con el plazo legal. El exportador tiene 210 días corridos, desde que legaliza la salida, para informar el valor definitivo, y puede pedir una prórroga de hasta 90 ([Compendio de Normas Aduaneras, capítulo 4](https://www.aduana.cl/capitulo-4-salida-de-mercancias/aduana/2007-02-16/180251.html), numeral 12). En el archivo de 2025, publicado el 2 de enero de 2026, el porcentaje ajustado cae de 72% en mayo a 63% en junio y 38% en julio. En el de 2026, publicado el 4 de diciembre, cae un mes antes: de 74% en abril a 61% en mayo y 43% en junio.

Los valores definitivos de 2025 ya deberían estar informados. Para una salida del 31 de diciembre, el plazo con todas sus prórrogas venció el 16 de diciembre de 2026: 50 días para legalizarla y 300 para el informe. Aduanas no respondió si puede entregar los archivos con esos valores. Su última tabla multianual, del 31 de marzo de 2026, trae revisados 2022 a 2024 y deja 2025 igual al archivo.

Las tablas oficiales por código sí incluyen revisiones posteriores:

| Años | Tabla mensual oficial | Tabla anual oficial |
|---|---|---|
| 2018 a 2021 | Difiere del archivo. En diciembre de 2020 el archivo está 10,8% por debajo | Igual a la mensual |
| 2022 a 2024 | Igual al archivo | Difiere: el archivo está −1,23%, +1,22% y +0,46% |
| 2025 | Igual al archivo | Igual al archivo |

La diferencia entre el archivo y la tabla anual se concentra en pocos productos, distintos en cada año:

| Año | Archivo menos tabla (US$ MM) | Cobre (US$ MM) | Principales códigos |
|---|---|---|---|
| 2017 | −53 | −45 | Concentrados de cobre |
| 2018 | −86 | +67 | Cerezas (08092919), cobre sin refinar |
| 2019 | +666 | +50 | Semillas de maíz (10051010 y 10051090) y de girasol (12060010) |
| 2020 | −2.382 | −1.976 | Concentrados y cátodos de cobre |
| 2021 | −1.299 | −436 | Concentrados de cobre, hierro, cerezas y litio |
| 2022 | −1.217 | −286 | Concentrados de cobre, celulosa y litio |
| 2023 | +1.165 | +42 | Litio (28369190, 28369130 y 28252011), unos +1.180 |
| 2024 | +464 | +201 | Concentrados de cobre y litio |

Los ajustes tardíos son una explicación verosímil para el cobre, el litio, la celulosa y la fruta, que se venden con precio por definir. En 2019 la causa parece otra: en mayo, las tres semillas suman US$ 504 MM en el archivo y 79 MM en la tabla oficial, lo que apunta a una corrección de valores. Eso explica casi todo el +7,9% de ese mes.

**Consecuencia para el IVU.** El efecto valor unitario puede distorsionarse cuando el precio se mueve entre el embarque y la liquidación. En el eslabón 2023-2024 el producto más expuesto es el litio. En el cobre la diferencia anual es menor de 0,5% en cátodos y concentrados para 2017, 2018, 2023 y 2024, aunque llega a 3,5% en algunos meses de 2018. El eslabón 2017-2018 requiere atención porque compara un año ajustado con otro que lo está solo en parte. El piloto mide ambos casos.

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
