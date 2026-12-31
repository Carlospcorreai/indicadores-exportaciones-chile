# Auditoría del proceso

Fecha: 23 de diciembre de 2026. El 29 de diciembre se actualizó el hallazgo 3 y se agregó el 16. Revisa el proceso completo, desde los archivos de Aduanas hasta el informe, con la exigencia de un artículo de investigación reproducible.

La hizo Claude (Anthropic) por encargo de Carlos Correa Iñiguez. Es el mismo asistente que escribió el código, así que no reemplaza la revisión de una persona ajena al proyecto.

## 1. Conclusión

- **La respuesta en dólares se sostiene en cobre.** El valor unitario domina en las 17 variantes y desde cualquier año de inicio.
- **En no cobre se sostiene la mitad.** La cantidad domina en todas las variantes y al partir de cualquier año entre 2012 y 2019. El signo del efecto valor unitario depende de la fórmula y su índice de 2025 queda entre 98,7 y 109,5.
- **En el total, el orden es una característica del período elegido.** La cantidad supera al valor unitario al partir de 2012. Desde cualquier año entre 2013 y 2021 pesa más el valor unitario.
- **El cálculo se puede repetir.** Una réplica escrita solo desde la metodología, sin las librerías del proyecto, da los mismos efectos hasta el centavo de dólar.
- **Falta para enviarlo a una revista:** el manuscrito y las decisiones de la sección 5, que corresponden al autor.

## 2. Hallazgos

| N.º | Hallazgo | Gravedad | Resolución |
|---|---|---|---|
| 1 | Pocos registros con cantidades o montos imposibles determinaban el índice de no cobre: 146,7 en 2025, frente a 98,7 sin ellos | Alta | Corregido. Regla de registros atípicos, fijada antes de calcular su efecto (`METODOLOGIA_IVU.md`, sección 7) |
| 2 | La lectura del total depende del año de inicio y no se decía | Alta | Corregido. Cuadro por año de inicio en el informe |
| 3 | Entre 2013 y 2025 el valor unitario de los concentrados sube 26% y el índice del Banco Central, 65% | Alta | Declarado. Entre 70% y 78% de la distancia corresponde al peso declarado, los precios definitivos de 2025 y la ley del mineral. El resto sigue abierto (`docs/indices_2012_2026.md`, sección 7.1.1) |
| 4 | Con la fórmula de Bennet, el efecto valor unitario de no cobre cambia de signo | Media | Declarado. Se publican tres fórmulas de índice y dos de descomposición |
| 5 | La comparación directa entre 2012 y 2025 se publicaba solo como índice. En dólares, el valor unitario explica 65% del aumento del cobre, frente a 87% encadenado | Media | Corregido. Es una variante más |
| 6 | Los montos en dólares corrientes incluyen la inflación internacional en el efecto valor unitario | Media | En parte. Los resultados se muestran también deflactados por el índice de valor unitario, que mide volumen. La inflación sigue en el efecto valor unitario (sección 5) |
| 7 | Un contraste con el Banco Central trataba como meses los trimestres de no cobre de 2014 | Media | Corregido. La distancia media pasa de 3,5 a 3,3 puntos y la correlación sigue en 0,95 |
| 8 | Algunos códigos cambian de medida entre años sin cambiar de unidad, como la madera 44079920 en 2016 | Media | Corregido. Regla de la sección 7.2 de la metodología |
| 9 | La metodología omitía siete detalles necesarios para repetir el cálculo | Media | Corregido. Ver sección 3 |
| 10 | El oro y los concentrados se miden en kilos, sin su contenido de metal. En 2014, el código 71081200 exportó 325 toneladas a US$ 3.496 por kilo, menos de un décimo del precio del oro | Media | Declarado. Sin oro, el índice de no cobre en 2025 es 106,2 |
| 11 | Los totales oficiales incluyen 18 registros inverosímiles por US$ 3.213 MM, uno de ellos de US$ 1.208 MM en 2016 | Media | Declarado. Se muestra el total sin ellos (`docs/serie_2012_2026.md`, sección 2) |
| 12 | 48 registros de cátodos hacia China, de 2019 a 2021, valen entre 24% y 42% de lo habitual (US$ 186 MM). Pueden ser otro producto mal clasificado | Baja | Excluidos por la regla. Sin confirmar con Aduanas |
| 13 | Los cuadros del documento de resultados se copiaban a mano | Baja | Corregido. Una prueba exige que correspondan a las tablas publicadas |
| 14 | Los filtros del índice del Banco Central se citan desde el resumen de su Estudio N.° 59, porque el documento completo no se pudo leer | Baja | En parte. Otra fuente del Banco confirma la fórmula (Moya, 2009). Faltan los filtros |
| 15 | Deflactadas con el índice principal, las exportaciones de no cobre crecen 46% entre 2012 y 2025. Con los otros cuatro cálculos crecen entre 32% y 36% | Media | Declarado. El informe muestra el rango junto al cálculo principal. Su fórmula se fijó antes de calcular el índice; la regla de registros atípicos, después de publicar la serie y sin conocer su efecto (sección 4) |
| 16 | Desde 2014 Aduanas pide declarar los productos mineros en kilos netos húmedos. Antes, cerca de la mitad del peso de los concentrados se declaraba seco. El cálculo principal junta ambas medidas: con peso bruto, el valor unitario de los concentrados sube 31% entre 2013 y 2025, frente a 26% en el cálculo principal. El hierro 26011110 tiene el mismo cambio, con un efecto de 0,1 a 0,2% en el índice de no cobre | Media | Declarado. El cálculo principal no cambia, porque el hallazgo es posterior a los resultados. La variante con peso bruto ya mostraba el efecto y mantiene la lectura |

## 3. Verificaciones

| Qué se revisó | Resultado |
|---|---|
| Réplica independiente (`make replica`) | Lee los archivos originales y usa solo la biblioteca estándar de Python. Los 280 efectos difieren menos de un centavo de dólar y los 280 índices, solo en el redondeo del sexto decimal. El valor deflactado de los grupos difiere menos de una parte en cien millones, por ese mismo redondeo |
| Clon limpio | Desde los archivos ya descargados, todas las tablas y el informe salen idénticos, byte a byte. La descarga no se repitió |
| Cálculo anterior a la regla | La variante "con todos los registros" reproduce lo publicado antes, con una diferencia relativa máxima de 5 en un billón |
| Totales oficiales | 2024 y 2025 coinciden por código y mes. Las diferencias de los demás años están en `docs/serie_2012_2026.md`, sección 3 |
| Fórmulas | Reproducen las tablas 6.2, 23.14 y 23.16 del manual del FMI |
| Identidades | Las seis partes suman la variación en cada año, grupo y variante. Índice de valor unitario por índice de cantidad es igual al índice de valor |
| Banco Mundial | Correlación mensual de 0,99 con el precio del cobre refinado |
| Banco Central | Correlación del total de 0,95, frente a 0,49 antes de la regla. Distancia media de 3,3 puntos, frente a 14,2 |
| Detección de errores | La regla marcaría 99,7% del valor de no cobre si su cantidad tuviera un error de mil veces; 82% con uno de diez, y 24% con uno de dos |
| Texto del informe | El programa se detiene si los datos dejan de sostener una de las afirmaciones del texto |

**Detalles que faltaban en la metodología.** Aparecieron al escribir la réplica:

1. los cuartiles se calculan con interpolación lineal;
2. la condición de peso neto y bruto se aplica aunque el producto tenga pocos registros;
3. el peso bruto reemplaza a la cantidad en toda la celda y en ambos años;
4. si además falta el peso bruto, la celda pasa a "no descomponible";
5. las 13 filas sin FOB de 2012 no entran a las celdas;
6. el coeficiente de variación usa la desviación muestral, sin ponderar;
7. la unidad principal de un código es la de mayor valor.

**Error muestral.** No corresponde calcularlo: los datos son el registro completo de exportaciones. La incertidumbre viene de los criterios de medición y se muestra con las variantes.

## 4. Registro de decisiones

Los criterios del cálculo principal quedaron en un commit anterior al de sus resultados. Las fechas son las del repositorio local: los commits se subieron a GitHub cuando los resultados de su etapa ya existían, así que no hay un registro externo de ese orden. En una próxima etapa conviene subir los criterios antes de calcular.

| Fecha | Decisión | Qué se conocía | Commit |
|---|---|---|---|
| 22 de diciembre, 18:42 | Grupos A, B y C, frecuencia, unidades y celdas atípicas | Datos de 2023 y 2024, sin ningún índice calculado | `5a6b9d9` |
| 23 de diciembre, 01:26 | Reglas de lectura, variantes y familias arancelarias | Índice del piloto 2023–2024 | `06d76ad` |
| 23 de diciembre, 14:21 | Regla de registros atípicos, cambio de medida, nuevas variantes, trimestres hasta 2016–2017 | Índices publicados sin la regla. No se conocía su efecto | `2806dde` |
| 23 de diciembre, 14:39 | Törnqvist, Montgomery–Vartia y precio internacional en los concentrados | Todos los resultados | `3ea5088` |
| 23 de diciembre | Cuadro por año de inicio | Todos los resultados | `c6d3cc2` |
| 23 de diciembre | Valor deflactado por el índice de valor unitario | Todos los resultados | El que agrega `valor_deflactado.csv` |
| 28 a 30 de diciembre | Revisión de la distancia de los concentrados con el Banco Central. El cálculo principal se mantiene. Se repite con `make concentrados` | Todos los resultados | `5d95647`, y los que agregan las tablas de `contraste/` |

Las decisiones tomadas con resultados a la vista no cambian el cálculo principal. La regla de registros atípicos sí lo cambia, y por eso el informe muestra siempre el resultado anterior.

## 5. Decisiones del autor antes del envío

1. **Manuscrito.** Este repositorio respalda un artículo, pero no lo contiene. Faltan la revisión de literatura, el aporte frente a estudios previos sobre Chile y la discusión.
2. **Revista, idioma y clasificación JEL.** Posibles códigos: F14 (comercio), C43 (números índice) y Q31 (recursos no renovables).
3. **Datos de Aduanas.** Aduanas respondió el 31 de diciembre de 2026 la consulta del autor: sus datos se pueden usar en publicaciones con mención de la fuente, y también muestras de registros. No se refirió a los archivos completos, que siguen fuera del repositorio, ni dijo si puede entregar los de 2018 en adelante con los valores definitivos. Ese mismo día se le preguntó de nuevo por ambas cosas, y falta su respuesta. Falta decidir también si se agrega una muestra. `docs/replicacion.md` trae una declaración de disponibilidad.
4. **Depósito permanente y licencia.** Un DOI para el código y las tablas agregadas, por ejemplo en Zenodo, que también acepta archivos con [embargo](https://about.zenodo.org/policies/) hasta la fecha que fije el autor. Los textos, las figuras y las tablas tienen los derechos reservados; la revista puede pedir una licencia abierta o una cesión de derechos.
5. **Deflactor.** El autor eligió mostrar los resultados en dólares FOB y deflactados por el índice de valor unitario. Un revisor puede pedir además dólares de poder de compra constante, que requieren un índice de precios externo.
6. **Documentos del Banco Central.** Leer completo el [Estudio N.° 59](https://www.bcentral.cl/contenido/-/details/estudio-economico-estadistico-n-59) y confirmar los filtros. Leer también su nota sobre las [diferencias con las cifras de Aduanas](https://www.bcentral.cl/w/publicaciones/estadistica/bdp-fuentes-y-metodos-2026/1-medicion-del-comercio-exterior-de-bienes-diferencias-entre-cifras-del-bcch-y-aduanas) y su recuadro de noviembre de 2026 sobre la [valorización del cobre](https://www.bcentral.cl/documents/33528/2546144/BDP_20261811__Recuadro_Valorizaci%C3%B3n_cobre_fruta.pdf/9a65e52c-ec4b-42a3-e07d-d970de2d2347?t=1795026941335). El sitio no permitió leerlos de forma automática.
7. **Concentrados.** Entre 22% y 30% de la distancia con el Banco Central sigue sin causa. El 31 de diciembre de 2026 se consultó a Cochilco si su cobre fino es el contenido total o el pagable, si su serie es comparable entre 2012 y 2025, y si conoce la razón de la diferencia con el Banco desde 2016. Falta su respuesta. El Banco no ha confirmado que su cantidad sea cobre fino, como indican sus informes hasta 2015. La comparación con Cochilco llega a 2020: faltan los informes trimestrales del Banco de 2021 a 2024, que no se pudieron leer de forma automática.
8. **Revisión externa.** Una persona ajena al proyecto debería repetir el cálculo y revisar los supuestos.
9. **Declaraciones.** ORCID, financiamiento, conflictos de interés, contribuciones y uso de inteligencia artificial. Para esta última, el autor puede partir de este borrador y ajustarlo a lo que hizo: "El código, los documentos y la auditoría se prepararon con ayuda de Claude (Anthropic). El autor definió la pregunta, aprobó la metodología y asume la responsabilidad por el contenido".
