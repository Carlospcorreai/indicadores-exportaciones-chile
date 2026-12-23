# Metodología de los índices de valor unitario (IVU) de exportaciones

© 2026 Carlos Correa Iñiguez. Todos los derechos reservados. Se puede leer, enlazar y citar con mención del autor y la fuente. Reproducirla, traducirla, adaptarla o publicarla en otro lugar requiere su autorización escrita ([condiciones](README.md#licencia-y-derechos-de-autor)).

**Cómo citarla:** Correa Iñiguez, C. (2026). *Metodología de los índices de valor unitario (IVU) de exportaciones*. Versión del 23 de diciembre de 2026. https://github.com/Carlospcorreai/indicadores-exportaciones-chile/blob/main/METODOLOGIA_IVU.md

Metodología aprobada por Carlos el 22 de diciembre de 2026. Complementa las secciones 6 y 7 de `PLAN.md`. Las reglas se fijan antes de calcular los índices; el piloto 2023-2024 está en `docs/piloto_2024.md`.

**Fuente principal:** FMI y otros (2009), *Export and Import Price Index Manual: Theory and Practice*. Las citas van por párrafo: §2.14 es el párrafo 14 del capítulo 2. Lo marcado como **[criterio propio]** es una decisión para este proyecto que el manual no prescribe.

## 1. Alcance del índice

El manual es crítico con los IVU y el informe debe decirlo.

- Un IVU mezcla variaciones de precio y de composición, por lo que no es un índice de precios (§2.1, §2.23, §10.88).
- El manual recomienda avanzar hacia encuestas de precios a empresas o índices híbridos (§2.50, §2.74, §2.84). Este proyecto no dispone de esa encuesta.
- En Alemania y Japón, entre 1996 y 2006, el IVU y el índice de precios discreparon de forma sustancial. En cerca del 25% de las comparaciones mensuales tuvieron signo distinto (§2.47).
- Si solo hay IVU, la estrategia es mejorarlos con estratificación detallada, detección de atípicos sin eliminación automática y mejores fórmulas (§2.67 a §2.73, §2.76).

**Consecuencia para la redacción.** Los resultados se llaman "índice de valor unitario" e "índice de cantidad", y los efectos, "efecto valor unitario" y "efecto cantidad". La pregunta del proyecto se mantiene y el informe explica que el valor unitario aproxima el precio.

## 2. Contraste con el plan

| Tema | Plan del 22 de diciembre | Manual | Propuesta |
|---|---|---|---|
| Cantidad | `PESO_BRUTO_KG`; `CANTIDAD_MERCANCIA` como sensibilidad | Solo peso neto y otras unidades sirven para el índice (§5.12) | **Contradicción.** Invertir el orden, con prueba previa en el piloto |
| Unidad de cálculo | Código de 8 dígitos y año | Código por país de destino y mes o trimestre (§6.17, §6.22) | **Cambio.** Código, país y mes |
| Estacionalidad | No se trata | Cada producto en cada mes es un producto anual distinto (§23.35) | **Vacío.** Comparar cada mes con el mismo mes del año anterior |
| Homogeneidad | Se menciona como limitación | Probar la dispersión antes de usar el valor unitario (§6.19 a §6.22) | **Vacío.** Clasificar los productos en tres grupos |
| Fórmula | Fisher encadenado y LMDI | Fisher, Törnqvist o Walsh (§2.73); encadenamiento anual (§10.168) | Coincide. Fisher es el índice principal. El manual no trata LMDI, que se conserva para repartir dólares |
| Atípicos | Se marcan y se muestra con y sin ellos | Detectar sin eliminar automáticamente (§2.76, §10.188) | Coincide. Se fija el método. Desde el 23 de diciembre el cálculo principal excluye registros atípicos y se aparta del manual (sección 7) |
| Productos nuevos | Categoría aparte | Los índices suponen que no hay productos nuevos ni desaparecidos (§16.8, nota 4) | Coincide |
| Nombre | Índices y efectos de precio | El IVU no es un índice de precios (§10.88) | Ajustar los nombres |

## 3. Datos de entrada

**Valor.** `FOBUS_AJUSTADO_IVV`. La valoración FOB es la recomendada para exportaciones (§4.15, §5.7). Los servicios quedan fuera del IVU, porque la aduana no entrega para ellos una cantidad utilizable (§2.35, §5.14).

**Cantidad, en orden de preferencia:**

1. Peso neto. Ninguna columna lleva ese nombre, pero `CANTIDAD_MERCANCIA` lo entrega cuando la unidad de medida es 6 (kilo neto). Cubre entre 91% y 97% del valor exportado (`docs/hallazgos_fase1.md`, sección 1).
2. `CANTIDAD_MERCANCIA` en otra unidad, cuando el código usa una sola unidad de medida en los dos períodos. El IVU cambia si se mezclan unidades (§2.25, §2.26).
3. `PESO_BRUTO_KG` como respaldo **[criterio propio]**, solo si falta la cantidad o si cambió de medida entre los dos años (sección 7.2), e identificado en los resultados con el porcentaje del valor que depende de él. No rescata celdas con unidades mezcladas o distintas entre años, que pasan a "no descomponible" (sección 5.1).

La elección se hace por celda y es la misma en los dos años de cada comparación: si algún registro de la celda, en cualquiera de los dos años, no trae una cantidad positiva, la celda completa usa el peso bruto; si además a algún registro le falta el peso bruto, pasa a "no descomponible". En el piloto se compara `CANTIDAD_MERCANCIA` con el peso bruto en los códigos medidos en kilos: una razón estable y no mayor que 1 apoya su uso.

**Condiciones de cada celda.** Valor y cantidad positivos en ambos períodos, como supone la teoría del índice (§17.97). Los ajustes negativos se suman dentro de su celda. Si el neto no es positivo, la celda pasa a "no descomponible". Las filas sin FOB, 13 en total y todas de 2012, no entran a las celdas.

**Moneda.** El manual mide el precio que enfrenta el residente, en moneda nacional (§11.140), y admite índices en moneda extranjera como complemento (§11.141). Se mantiene el dólar porque la pregunta se refiere a exportaciones en dólares **[criterio propio]**. La versión en pesos queda como extensión.

## 4. Celda elemental

Una celda es la combinación de código de 8 dígitos (o familia arancelaria), país de destino y mes. Su valor unitario es:

    u(i,m,t) = Σ V / Σ Q        (ecuación 2.1, §2.14)

Dentro de la celda se usa el valor unitario y entre celdas, un índice de Fisher. Es la combinación que corresponde según Silver (2010): el valor unitario agrega bien bienes homogéneos y un índice superlativo, los heterogéneos.

**Destino.** Separar por país reduce el efecto de composición (§2.68, §2.85), con dos límites:

- En un producto homogéneo vendido a distintos precios según el país, el cambio de destino es un cambio legítimo del precio medio. Separar por país lo ocultaría (§2.69).
- Desagregar puede aumentar el sesgo cuando los sesgos dentro de los grupos y entre ellos tienen signos opuestos (Apéndice 2.1, §2.89 y §2.90).

Por eso los cátodos de cobre refinado se calculan sin separar por país y el resto se separa por país **[criterio propio]**. Se publican ambas variantes para cobre y no cobre.

**Prueba de homogeneidad.** El manual propone calcular el coeficiente de variación de los valores unitarios de cada celda y revisar las que superen 0,5 (§6.22). Aquí es la desviación estándar muestral dividida por la media, sin ponderar, de los valores unitarios de las filas de la celda en cada año. Aclara que las pruebas son ilustrativas y que los parámetros se calibran con datos propios (§6.17).

Aquí hay una limitación: el manual usa documentos individuales y cada fila de esta base ya es un grupo agregado. La dispersión medida será en general menor que la real, así que aprobar la prueba es una señal débil de homogeneidad.

| Grupo | Criterio **[criterio propio]** | Uso |
|---|---|---|
| A. Utilizable | Coeficiente de hasta 0,5 de forma sistemática y unidad única | Entra al índice |
| B. Con reserva | Coeficiente mayor que 0,5 o serie errática | Entra al índice principal, con resultado aparte que lo excluye |
| C. No utilizable | Bienes únicos o muy diferenciados, como naves y maquinaria (§2.8, §2.36, §5.10), o sin cantidad válida | Va a "no descomponible" |

La lista del grupo C se fija antes de ver los resultados del índice y se versiona en `config/`. No se imputan precios al grupo C: se informa cuánto valor representa. El manual permite imputar con la variación de productos similares (§2.57, §2.58), y esa opción queda como sensibilidad.

## 5. Fórmulas

### 5.1 Índice anual principal

Cada par de años se compara mes con mes, solo con las celdas presentes en ambos (conjunto M). Cada combinación de celda y mes cuenta como un producto (§23.35 a §23.37).

La agregación entre productos se pondera por valor FOB (decisión de Carlos, 22 de diciembre de 2026). Para cada celda i:

    Relativo      r(i) = u(i,t) / u(i,t−1)
    Ponderador    s(i,t) = V(i,t) / Σ V(j,t), con V en FOB y j en M     (16.7)

    Laspeyres     PL = Σ s(i,t−1) · r(i)                                (16.8, §16.14)
    Paasche       PP = 1 / Σ [ s(i,t) / r(i) ]                          (16.9, §16.15)
    Fisher        PF = √(PL · PP)                                       (§16.21, §23.36, §23.37)
    Cantidad      QF = [V(t)/V(t−1)] / PF                               (16.4)

Laspeyres es un promedio aritmético de relativos con el FOB del año anterior, y Paasche, un promedio armónico con el FOB del año corriente. Fisher usa así el FOB de ambos años.

**Equivalencia.** Esta forma da el mismo resultado que la escrita con cantidades (ecuaciones 16.5 y 16.6), porque en cada celda V = u · q. La fórmula aprobada no cambia.

**Unidades de medida.** Las cantidades de productos distintos nunca se suman. Los relativos no tienen unidad, de modo que se pueden agregar productos medidos en kilos, litros o unidades. Fisher cumple la prueba de invariancia ante cambios de unidad (prueba T10, §17.57). Quedan dos condiciones:

- Dentro de cada celda, la unidad debe ser la misma en los dos años. Si cambia sin una conversión exacta, la celda pasa a "no descomponible".
- Dentro de cada celda, o de cada familia arancelaria, solo se suman cantidades en la misma unidad (§2.26, §10.87). La ponderación por FOB no corrige una mezcla de unidades ni de calidades en ese nivel.

Las sumas recorren todas las celdas y meses de M, y V se mide sobre M. Los eslabones anuales se multiplican, con 2012 = 100 (§16.78).

- **Por qué Fisher:** trata ambos períodos de forma simétrica y la aduana entrega cantidades corrientes, lo que permite calcularlo (§2.73, §10.92).
- **Por qué encadenar por año:** actualiza las ponderaciones y facilita incorporar productos (§2.73, §10.168).
- **2026:** se compara enero a noviembre con los mismos meses de 2025. El eslabón se rotula como parcial.

Los subíndices son cobre refinado, concentrados, total cobre, no cobre y total.

**Otras fórmulas.** Con las mismas celdas se publican dos índices más, como control de la fórmula:

    Törnqvist            ln PT = Σ ½ [s(i,t−1) + s(i,t)] · ln r(i)
    Montgomery–Vartia    ln PMV = Σ L(V(i,t), V(i,t−1)) · ln r(i) / L(V(t), V(t−1))

Törnqvist es superlativo, igual que Fisher. Montgomery–Vartia (Vartia, 1976) es el índice que corresponde a la descomposición LMDI de la sección 5.3: su logaritmo es el efecto valor unitario dividido por la media logarítmica del valor total. Si Fisher y LMDI dan una lectura distinta, la diferencia viene de la fórmula y se ve al comparar ambos índices.

### 5.2 Índices mensuales

- **Variación a 12 meses:** Fisher de cada mes contra el mismo mes del año anterior (§23.16).
- **Año móvil:** últimos 12 meses contra los 12 anteriores. Es el indicador más fiable de la tendencia anual con frecuencia mensual (§23.45, §23.98).
- **No se encadena mes a mes**, por la deriva que producen los datos estacionales o volátiles (§10.92, §16.83 nota 62, capítulo 2 nota 30).

### 5.3 Descomposición en dólares

    ΔV total = efecto valor unitario + efecto cantidad + nuevos y discontinuados
               + sin celda comparable + registros atípicos + no descomponible

Los dos primeros se calculan sobre las mismas celdas del Fisher con LMDI (Ang, 2005), una decisión del plan que no viene del manual. Para cada celda i, con L(a, b) = (a − b) / ln(a/b):

    Efecto valor unitario   Σ L(V(i,t), V(i,t−1)) · ln r(i)
    Efecto cantidad         Σ L(V(i,t), V(i,t−1)) · ln [Q(i,t)/Q(i,t−1)]

Ambos suman exactamente la variación de las celdas comparables. Como sensibilidad se usa la fórmula de Bennet (1920), que Diewert (2005) justifica con la teoría de índices y reparte la variación con diferencias:

    Efecto valor unitario   ½ Σ [Q(i,t−1) + Q(i,t)] · [u(i,t) − u(i,t−1)]
    Efecto cantidad         ½ Σ [u(i,t−1) + u(i,t)] · [Q(i,t) − Q(i,t−1)]

La misma descomposición se publica para la comparación directa entre 2012 y 2025, que usa solo los dos años extremos. Encadenar suma los efectos de cada año, valorados con el comercio de ese año. La directa empareja menos celdas y no recoge lo que ocurrió entre medio.

Las contribuciones de cada producto al Fisher se obtienen con su descomposición aditiva exacta (§17.70 a §17.73, ecuaciones 17.38 a 17.43).

Con cruces por país y mes aparecerán más celdas sin pareja que con el código anual. Un código que siguió exportándose, pero cambió de destino o de mes, se informa como "sin celda comparable". La etiqueta "nuevo o discontinuado" queda para los códigos ausentes en todo el año.

## 6. Cobre

El manual no trata el contenido metálico, los cargos de tratamiento y refinación ni los precios provisorios. Lo que sigue combina sus principios con criterio propio.

- **Cátodos:** es el caso más favorable para un IVU. Se contrasta con el precio internacional; el manual acepta la Bolsa de Metales de Londres como fuente secundaria (§11.66) y advierte que difiere de los precios de transacción (§11.67).
- **Concentrados:** se calculan aparte. La ley, la humedad y los cargos de tratamiento cambian el valor por kilo sin que cambie el precio del cobre. El coeficiente de variación y la distancia al precio internacional se publican junto al índice.
- **Sensibilidad híbrida:** se reemplaza el IVU de cátodos por el precio internacional dentro del índice agregado (§2.51 a §2.55, §12.57).
- **Ventas "bajo condición":** los meses recientes son provisorios. Cada actualización recalcula la serie y conserva la versión anterior. El manual admite revisar los índices cuando llegan mejores datos (§10.160).

## 7. Registros y celdas atípicas

Hay dos pruebas. La primera revisa el nivel del valor unitario de cada registro y decide qué entra al cálculo. La segunda revisa la variación de cada celda y sirve como sensibilidad.

### 7.1 Registros atípicos

Un registro es una fila del archivo de Aduanas. Es atípico si cumple una de estas condiciones. Todos los umbrales están en `config/parametros.toml`, sección `registros_atipicos`.

| Condición | Regla | Origen |
|---|---|---|
| Neto mayor que el bruto | En kilos, el peso neto es más del doble del peso bruto | Imposible físico **[criterio propio]** |
| Ajuste de valor | El ajuste posterior multiplica o divide el FOB original por más de 20 y aleja el valor unitario de la mediana de su producto | El factor viene de la regla de registros inverosímiles, aprobada antes **[criterio propio]** |
| Valor unitario | El logaritmo del valor unitario queda más de 3 rangos intercuartílicos bajo el primer cuartil o sobre el tercero. El límite nunca está a menos de 2 ni a más de 100 veces la mediana | Vallas exteriores de Tukey (1977), sobre el logaritmo como en UNSD (2007). El tope de 100 es el de UNSD (2019) y del CEPII (Berthou y Emlinger, 2011) |

**Grupo de referencia.** Cada registro se compara con los del mismo código y unidad, en el mismo mes si hay al menos 20. Si no, en el trimestre, el año o toda la serie. Con menos de 20 registros en toda la serie solo se revisa la condición de peso neto y bruto, que no necesita referencia. Los cuartiles y la mediana se calculan sobre el logaritmo natural del valor unitario, con interpolación lineal entre los valores ordenados. Nunca se comparan códigos distintos: al probarlo, el sulfato de litio y las matas de cobre quedaban marcados por parecerse poco a sus vecinos de partida.

**Por qué 3 rangos.** UNSD (2007) usa 1,5 rangos para apartar observaciones al calcular un valor de referencia. Aquí el registro sale del cálculo principal, así que se usa el límite más prudente de la misma familia de reglas (Tukey, 1977; Hoaglin, Iglewicz y Tukey, 1986). En una distribución normal, 1,5 rangos dejan fuera 7 de cada mil observaciones y 3 rangos, 2 de cada millón. La opción de 1,5 es una sensibilidad.

**Por qué un mínimo de 2 veces la mediana.** En códigos muy homogéneos las vallas quedan tan cerca de la mediana que marcarían cambios normales de precio. El precio internacional del cobre nunca se duplicó ni cayó a la mitad en seis meses entre 2012 y 2026 (el mayor cambio fue de 1,44 veces).

**Qué no se evalúa.** Servicios, grupo C y registros con FOB o cantidad no positivos, que conservan su tratamiento.

**Relación con el manual.** El manual pide detectar atípicos y desaconseja eliminarlos en forma automática (§2.76, §10.188). Teme que se borren cambios de precio legítimos y pide confirmar con la empresa (§2.71). Con registros públicos y anónimos esa confirmación no es posible, y el mismo párrafo reconoce que la escala suele impedirla. Esta regla se aparta de la recomendación con cuatro resguardos:

- Compara niveles dentro del mismo producto y período. Si todo el producto cambia de precio, cambia también su mediana y nada se marca.
- Los límites son amplios y usan cuartiles, que resisten los propios atípicos.
- El monto excluido queda a la vista en la descomposición.
- El resultado con todos los registros se publica junto al principal.

**Tratamiento.** El registro sale del valor unitario y de la cantidad. Su FOB se informa en una parte propia de la descomposición, "registros atípicos", de modo que los totales exportados siguen siendo los oficiales. La marca pertenece al registro y es la misma en todas las variantes, salvo en las que cambian la regla.

Naciones Unidas y el ITC conservan el registro y estiman su cantidad con el valor unitario habitual. Aquí esa opción es una sensibilidad: la mayor parte del valor marcado está sobre lo habitual, y muchos de esos montos son errores de valor. Estimar la cantidad con un monto equivocado crearía exportaciones que no existieron. Berthou y Emlinger (2011) también eliminan la observación y advierten que estimar cantidades reduce la dispersión.

"Atípico" describe una distancia estadística y no demuestra un error. `docs/atipicos.md` separa los registros que vuelven a lo habitual al usar el FOB original, los que lo hacen al usar el peso bruto y los que no tienen otra señal.

**Actualizaciones.** Cada corrida recalcula las referencias con todos los datos disponibles. En los productos con pocos registros, que se comparan con su año o con toda la serie, una marca puede cambiar al llegar meses nuevos.

**Alcance de la regla, medido antes de calcular índices.** Porcentajes del valor evaluable.

| Medida | Total | Cobre | No cobre |
|---|---|---|---|
| Valor marcado, 2012–2026 | 0,81% | 0,12% | 1,55% |
| Valor cuyo registro quedaría marcado con un error de 1.000 veces en la cantidad | 99,9% | 100,0% | 99,7% |
| Lo mismo, con un error de 100 veces | 98,1% | 100,0% | 96,0% |
| Lo mismo, con un error de 10 veces | 91,4% | 99,9% | 82,3% |
| Lo mismo, con un error de 2 veces | 27,6% | 30,5% | 24,4% |

La detección cuenta solo la condición del valor unitario, así que es un mínimo. La regla marca 2,7% de los registros evaluables y contiene los 18 registros inverosímiles de `docs/serie_2012_2026.md`. Los errores pequeños en productos heterogéneos no se detectan.

### 7.2 Cantidades que cambian de medida

Algunos códigos registran la cantidad en otra medida desde un año dado, sin que cambie la unidad declarada. Dos casos: la madera 44079920, cuya cantidad por kilo bruto salta más de 700 veces en 2016 con el mismo valor por kilo, y los neumáticos 40111000 hacia Estados Unidos, que cambian unas 16 veces en varios meses de 2026.

Una celda cambió de medida si todos sus registros traen cantidad y peso bruto y entre los dos años se cumplen las tres condiciones:

1. la razón entre cantidad y peso bruto cambia más de 2 veces;
2. el valor por unidad de cantidad cambia más de 2 veces;
3. el valor por kilo bruto cambia menos de 2 veces.

En esas celdas el peso bruto reemplaza a la cantidad en ambos años, como ya estaba previsto cuando la cantidad falta (sección 3). El ITC (2010) usa la misma lógica: exige que la cantidad y el valor unitario se alejen en sentidos opuestos. Las celdas corregidas suman menos de 0,1% del valor no cobre comparable en 13 eslabones y 0,3% en 2025–2026.

### 7.3 Celdas atípicas

Esta prueba se aplica a las variaciones de valor unitario (§10.180) y viene de Hidiroglou y Berthelot (1986).

1. Calcular la razón R de cada celda contra el mismo mes del año anterior.
2. Transformarla para tratar igual alzas y bajas: S = 1 − Rm/R si R < Rm; S = R/Rm − 1 si R ≥ Rm, con Rm la mediana del grupo (§10.192).
3. Marcar las celdas que se alejan más de C veces la distancia entre la mediana y los cuartiles. Se parte con C = 4 y se ensayan otros valores (§10.190, §10.191).
4. Fijar una distancia mínima, para no marcar cambios pequeños, y agrupar códigos afines si hay pocas observaciones (§10.192). El 5% del manual es para cambios mensuales; aquí se calibró en el piloto.
5. Ordenar las celdas marcadas por su impacto en el índice y revisar primero las mayores (§10.197).

El índice principal conserva estas celdas y se publica otro sin ellas. Aquí no es posible verificar con el exportador, como pide el manual (§2.71), y el informe lo declara.

### 7.4 Cambio de criterio del 23 de diciembre de 2026

Hasta esa fecha el cálculo principal conservaba todos los registros. Carlos pidió aplicar una metodología de atípicos a los registros, con la serie ya publicada. La regla se fijó así:

- **Lo que se sabía.** El índice principal de no cobre estaba distorsionado por pocos registros con cantidades mal anotadas, y sin celdas atípicas se acercaba al índice del Banco Central.
- **Lo que no se sabía.** El efecto de esta regla sobre los índices y la descomposición. Los umbrales se eligieron con la literatura, el precio internacional del cobre, el valor marcado y los registros marcados, revisados uno a uno entre los de mayor monto.
- **Lo que se ajustó al revisar los registros.** Se agregó el tope de 100 veces, porque en códigos muy dispersos las vallas se abren sin límite; la condición de peso neto, porque el registro más distorsionante de la serie (29.041.000 kilos netos con 2 kilos brutos) no quedaba marcado; y la de ajuste de valor, por las semillas de 2019.
- **Consecuencia en la frecuencia.** Sin los atípicos, la cobertura mensual de no cobre baja de 80% en 2014–2015, 2015–2016 y 2016–2017. El criterio de la sección 11 pide entonces usar trimestres y se aplicó sin cambiarlo.

El cálculo anterior se conserva sin cambios como la variante "con todos los registros": ningún registro excluido, ninguna medida corregida y trimestres solo hasta 2013–2014, que es lo que pide el criterio de cobertura con esos datos. El informe lo muestra al lado del principal en no cobre.

## 8. Cambios de arancel

En 2016-2017, 2019-2020 y 2021-2022 se usan las familias comparables del plan. El cambio de 2020 viene del Decreto 458/2019, vigente desde el 1 de enero de ese año. Afecta 41 pares de códigos, entre ellos los del carbonato y el hidróxido de litio.

Las familias se construyen con las tablas de correlación de Aduanas (2012-2017-2020 y 2017-2022). Aduanas advierte que son referenciales y que algunas correspondencias son parciales: un código nuevo puede contener solo parte de las mercancías del anterior.

El manual advierte que un cambio de clasificación puede hacer que no tenga sentido enlazar las series y recomienda recalcular hacia atrás al menos un año (§10.149).

- Correspondencia de uno a uno: se enlaza directamente.
- Varios códigos con la misma unidad y grupo A: se agrupan solo para ese eslabón, y luego se vuelve al código detallado.
- Familias heterogéneas o con unidades distintas: "no descomponible".

Los tres eslabones se publican con su cobertura.

Reglas aplicadas en la fase 3:

- La familia incluye todos los códigos vinculados entre sí, en cualquier dirección, y se usa solo en su eslabón.
- Los códigos que solo cambian de número se enlazan sin otra prueba.
- Las familias que solo dividen un código (1 a n) o solo unen varios (n a 1) se tratan como un código más: entran al índice y se clasifican en A o B.
- Las que mezclan varios códigos antiguos con varios nuevos (n a n) deben cumplir el grupo A. Si no, pasan a "no descomponible".
- En todos los casos, los códigos de la familia deben tener la misma unidad principal, que es la de mayor valor FOB de cada código en cada año.
- Ambos años de un eslabón usan la clasificación de productos del año más reciente.

La prueba se limitó a las familias n a n el 23 de diciembre de 2026, antes de calcular índices con familias. Exigirla a todas dejaba la cobertura de no cobre bajo 80% en 2016–2017 y 2021–2022 (`docs/serie_2012_2026.md`, sección 6).

## 9. Control de calidad

| Control | Qué se informa | Referencia |
|---|---|---|
| Cobertura | Porcentaje del valor en celdas comparables, por año y grupo | §2.39 |
| Distancia entre Laspeyres y Paasche | PL/PP por eslabón | §16.84, §16.86 |
| Deriva | Encadenado contra comparación directa 2012-2025, sobre familias arancelarias comparables | §16.85, §16.97, §23.98 |
| Identidad | PF × QF = V(t)/V(t−1) | §16.9 |
| Precio internacional | IVU de cátodos contra el precio del cobre | §11.66, §12.57 |
| Referencia nacional | Contra el IVU de exportaciones del Banco Central | Ver abajo |
| Réplica | Índices y efectos recalculados desde los archivos originales con un programa que no comparte código con el proyecto (`make replica`) | |

La comparación directa importa porque el precio del cobre sube y baja, y encadenar no es apropiado cuando los precios oscilan (§16.85). Si la distancia es grande, se publican ambas series y se explica.

**Banco Central de Chile.** Publica IVU trimestrales de exportaciones, calculados con registros de Aduanas mediante un Laspeyres de base móvil empalmado ([Estudio Económico Estadístico N.° 59](https://www.bcentral.cl/contenido/-/details/estudio-economico-estadistico-n-59)). Una presentación del propio Banco confirma esa fórmula y agrega que la cantidad se obtiene por residuo (Moya, 2009). Según el estudio, las exportaciones se calculan por ítem arancelario, y el cobre y la fruta quedan exentos de algunos filtros. Las diferencias de fórmula, celda y filtros impiden esperar una coincidencia exacta. Para acercar la comparación se calcula también un Laspeyres por código, sin país ni celdas atípicas.

**Sensibilidades del índice**, de una en una, con la lista de la sección 12. Se presenta el rango de resultados junto a la estimación principal.

**Evaluación de la regla de atípicos.** Se informan con y sin ella la distancia entre Laspeyres y Paasche, la distancia entre el índice encadenado y el directo, y el contraste con el Banco Central. Estas medidas no eligen la regla, que ya está fija, y ninguna depende de si domina el precio o la cantidad.

**Meses alejados del precio internacional.** El valor unitario mensual del cobre refinado y de los concentrados se compara con el precio del Banco Mundial. Sirve para revisar los datos y no cambia los índices. **[criterio propio]**

- El valor unitario excluye los registros atípicos. La diferencia con todos los registros se publica al lado.
- La diferencia de un mes es su valor unitario dividido por el precio y por la relación habitual del año, menos 1. La relación habitual es la mediana anual de valor unitario entre precio, porque el concentrado vale una fracción del metal.
- Desde 3% se busca una causa, que debe alcanzar para explicar al menos la mitad de la diferencia. En orden: un registro anómalo, un precio provisorio cercano al del mes anterior, o el precio de otro mes (el anterior o el promedio de los tres siguientes).
- La causa es compatible con los datos y no queda demostrada caso a caso. Una prueba reparte al azar los cambios de precio entre los 12 meses con mayor diferencia. En refinado la regla se cumple en 12 de 12 meses (5,0 esperables por azar); en concentrados, en 9 de 12 (2,0 esperables).

**Tablero.** Calcula el valor deflactado de la sección 13 para cualquier selección de productos. Las cuatro sumas del Fisher se agregan entre productos, así que cada selección tiene su propio índice exacto. Las series del Banco Central se usan solo si su valor en dólares se parece al de Aduanas (`config/externas.toml`).

## 10. Pruebas numéricas con ejemplos del manual

Repliqué estos ejemplos para usarlos como pruebas automáticas.

| Ejemplo | Resultado esperado | Réplica |
|---|---|---|
| Tabla 6.2, ítems 1 a 3 | PL 83,08; PP 96,20; PF 89,40 | Coincide |
| Tablas 23.1 y 23.2, encadenado, 1973 | PL 1,3994; PP 1,3791; PF 1,3892 (tabla 23.16) | Coincide, también 1971 y 1972 |
| Las mismas, base fija, 1973 | PL 1,4144; PP 1,3536; PF 1,3837 (tabla 23.14) | Coincide, también 1971 y 1972 |

Dos ejemplos del manual tienen erratas y no deben copiarse tal como están impresos:

- **Tabla 6.1:** las cantidades del período t suman 52 (12 + 10 + 30), no 49. El valor unitario medio es 43,27 y el índice, 102,07; el manual imprime 45,92 y 108,33. La conclusión se mantiene: el IVU sube aunque ningún precio cambió.
- **Tabla 2.1:** las cantidades de los dos períodos están intercambiadas respecto del texto. Con la tabla impresa el IVU es 1,48. Al intercambiarlas resulta 4,6/1,7 = 2,71, como dice §2.16, frente a una variación real de 2,0.

## 11. Criterios fijados en el piloto

Se fijaron con los datos de 2023 y 2024 antes de calcular cualquier índice y están en `config/parametros.toml` y `config/grupo_c.toml`. No se cambian después de ver la serie completa. Todos los umbrales son **[criterio propio]**. La única regla posterior es la de registros atípicos, documentada en la sección 7.4.

| Criterio | Regla | Resultado del piloto |
|---|---|---|
| Cantidad | `CANTIDAD_MERCANCIA`; el peso bruto solo reemplaza una cantidad ausente | El neto supera al bruto en códigos que suman 0,015% del valor. La razón entre neto y bruto cambia más de 5% entre años en códigos que suman 0,5%. Ningún bien necesitó el peso bruto |
| Unidad | Una sola por celda, igual en ambos años. Solo se convierten equivalencias exactas | Ninguna celda la incumple |
| Frecuencia | Mensual si las celdas pareadas cubren al menos 80% del valor de bienes no cobre. De 2012–2013 a 2016–2017 no cobre usa trimestres, y el cálculo mensual es una sensibilidad. El cobre es siempre mensual | 86,5% en 2023 y 86,1% en 2024. Se mantiene el mes |
| Grupo C | Capítulos 84 a 90 y 97, y códigos especiales (00 y 99) | US$ 2.539 MM en 2023 y 2.470 MM en 2024 |
| Grupo A | Al menos 80% del valor del código, en ambos años, en celdas con coeficiente de variación de hasta 0,5. Las celdas con una sola fila no aportan evidencia y cuentan en contra | Cátodos y concentrados quedan en A. En no cobre, 53% del valor pareado de 2024 queda en B |
| Celdas atípicas | C = 4 y distancia mínima de 10% entre la mediana y el cuartil. Con menos de 20 celdas, el código se compara con su partida o su capítulo. C sube solo si se marca más de 5% del valor pareado total, con cobre | Se marca 15% de las celdas, que suman 2,8% del valor |

El grupo B es grande en no cobre. Incluye cerezas, carbonato de litio y vino embotellado, cuyos valores unitarios varían mucho dentro de una misma celda. El resultado sin grupo B debe leerse junto al principal.

## 12. Reglas de lectura de la serie

Fijadas el 23 de diciembre de 2026, antes de calcular la serie de índices. Son **[criterio propio]**. La lista de variantes se amplió ese mismo día junto con la regla de registros atípicos, antes de calcular su efecto.

- **Respuesta principal:** 2012–2025, que son años completos. El tramo 2025–2026 compara enero a noviembre, se muestra aparte y es provisorio.
- **Conclusión robusta:** el signo de cada efecto y cuál de los dos es mayor se mantienen en todas las variantes. Si no, se informa qué variante la cambia.
- **Laspeyres/Paasche fuera de 0,95–1,05:** el año se marca y se lee junto al resultado sin celdas atípicas.
- **Encadenado y directo a más de 5% de distancia:** se publican ambos.
- **FOB original en ambos años:** es un control de los precios provisorios y no cuenta como variante, porque el piloto mostró que no reemplaza al valor ajustado.
- **Índices mensuales y de año móvil:** usan siempre celdas mensuales, también en los eslabones trimestrales.

**Variantes que cuentan para la robustez**

| Tema | Variante | Qué cambia |
|---|---|---|
| Atípicos | Con todos los registros | El cálculo publicado antes de la regla (sección 7.4) |
| Atípicos | Límites de 1,5 rangos | Vallas interiores de Tukey: marca más registros |
| Atípicos | Solo 100 veces la mediana | Regla de UNSD (2019) para el valor unitario: marca menos registros |
| Atípicos | Cantidad estimada | El registro atípico se conserva y su cantidad se estima con la mediana |
| Atípicos | Sin corregir la medida | No se aplica la sección 7.2 |
| Atípicos | Sin celdas atípicas | Se excluyen además las celdas de la sección 7.3 |
| Celdas | Sin grupo B | Se excluyen los productos heterogéneos |
| Celdas | Sin separar por país | Celdas de código y mes |
| Celdas | Año completo | Celdas de código, país y año |
| Celdas | Celdas mensuales | También en los eslabones trimestrales |
| Celdas | 6 dígitos | Subpartida en vez de código |
| Datos | Cifras oficiales revisadas | FOB y peso de las tablas de Aduanas |
| Datos | Peso bruto | En vez de la cantidad, en todos los códigos |
| Datos | Precio internacional en los cátodos | En vez de su valor unitario |
| Datos | Precio internacional en cátodos y concentrados | Agregada después de ver los resultados. Equivale a medir la cantidad en cobre pagado |
| Fórmula | Bennet | Reparte los dólares con diferencias (Bennet, 1920; Diewert, 2005) en vez de logaritmos |
| Fórmula | Comparación directa | 2012 contra 2025, sin encadenar |

La variante "sin registros inverosímiles" se retiró: sus 18 registros quedan excluidos en el cálculo principal.

**Precio internacional en los concentrados.** La cantidad de concentrados se mide en peso del mineral, porque los datos no informan la ley. Al comparar el acumulado con el índice del Banco Central apareció una distancia grande en 2013–2015 que este dato puede explicar. La variante reemplaza el valor unitario de los concentrados por el precio internacional del cobre del mes de embarque: supone que el valor por tonelada de cobre contenido sigue ese precio, y atribuye a cantidad cualquier cambio en la ley, en los descuentos por tratamiento o en el mes de referencia del precio. Se agregó el 23 de diciembre de 2026, después de ver los resultados. Por eso no se usa para elegir el cálculo principal.

**Cifras oficiales y registros atípicos.** La variante de cifras revisadas multiplica cada código por la razón entre la tabla oficial y el archivo. La tabla pudo conservar los registros atípicos o corregirlos. Se prueban ambas opciones y se usa la que deja la razón más cerca de 1.

**Influencia.** El acumulado 2012–2025 se recalcula quitando un producto a la vez y un año a la vez, con los productos del tablero. Muestra de qué depende el resultado. No cuenta como variante, porque cambia la pregunta y no el método. Si al quitar un solo elemento cambia la lectura, el documento de resultados lo dice.

**Año de inicio.** El acumulado hasta 2025 se publica desde cada año de inicio posible. Como los efectos anuales se suman, no requiere otro cálculo. Se agregó el 23 de diciembre de 2026, después de ver los resultados, y tampoco cuenta como variante.

## 13. Valor deflactado por el índice de valor unitario

Los resultados se presentan en dólares FOB corrientes y, al lado, deflactados por su índice de valor unitario. El autor lo pidió el 23 de diciembre de 2026, después de ver los resultados. Usa los índices ya calculados y no cambia ninguno. **[criterio propio]**

VD(t) = V(t) / [P(t) / P(2012)]

V(t) es el valor FOB total de un grupo o producto y P, su índice de Fisher encadenado. El manual llama deflactar a esta división, que convierte un valor en una medida de volumen (§1.156). En las celdas comparables el resultado sigue al índice de cantidad de Fisher, por la identidad de la sección 9.

- **Interpretación.** Estima cuánto valdría lo exportado en el año t con los valores unitarios de 2012. Mide volumen. Medir poder de compra requiere un índice de precios externo, que este proyecto no usa: la inflación internacional sigue incluida en los dólares FOB y en el efecto valor unitario.
- **Cobertura.** El índice de las celdas comparables se aplica a todo el valor del grupo, incluidos los servicios, los registros atípicos y las partes sin celda comparable. Por eso el valor deflactado no crece igual que el índice de cantidad.
- **Presentación.** El índice principal excluye los registros atípicos, y el cambio con todos los registros aparece al lado. El cambio 2012–2025 se informa además como rango entre cinco cálculos: Fisher, Törnqvist y Montgomery–Vartia encadenados, Fisher directo y Fisher sin celdas atípicas.
- **Año incompleto.** El último año se compara solo con los mismos meses del anterior: (1 + cambio del valor FOB) / (1 + cambio del índice) − 1.
- **Sumas.** Cada grupo o producto usa su propio índice. Los valores deflactados no suman el del total, porque los índices encadenados no son aditivos.
- **Avisos.** Por producto se cuentan los años en que las celdas comparables cubren menos de 80% del valor o Laspeyres y Paasche se alejan más de 5%. El índice de un producto se corta en el primer año sin celdas comparables.

El tablero usa 2012, 2018 o 2025 como base. La base cambia el nivel del valor deflactado y deja iguales sus variaciones.

## Referencias

- FMI, OIT, OCDE, Eurostat, CEPE y Banco Mundial (2009). *Export and Import Price Index Manual: Theory and Practice*. Capítulos usados: 1, 2, 4, 5, 6, 10, 11, 12, 16, 17 y 23. [Ficha del FMI](https://www.imf.org/en/publications/manuals-guides/issues/2016/12/31/export-and-import-price-index-manual-theory-and-practice-19587).
- Méndez, M. I. *Metodología de Cálculo de Índices de Valor Unitario de Exportaciones e Importaciones de Bienes*. Estudio Económico Estadístico N.° 59, Banco Central de Chile. Conviene confirmar en el PDF los detalles sobre filtros antes de citarlos.
- Ang, B. W. (2005). "The LMDI approach to decomposition analysis: a practical guide". *Energy Policy* 33(7), 867–871. [doi:10.1016/j.enpol.2003.10.010](https://doi.org/10.1016/j.enpol.2003.10.010).
- Bennet, T. L. (1920). "The Theory of Measurement of Changes in Cost of Living". *Journal of the Royal Statistical Society* 83(3), 455–462. [doi:10.2307/2340960](https://doi.org/10.2307/2340960).
- Berthou, A. y Emlinger, C. (2011). *The Trade Unit Values Database*. CEPII, documento de trabajo 2011-10, sección 2.3.
- Delachenal, C. (2010). *Identification of quantity outliers in Trade Map*. Centro de Comercio Internacional (ITC), Lusaka, noviembre de 2010. [Presentación](https://unstats.un.org/unsd/trade/WS%20Lusaka10/presentations/item14_itc_quantity_outlier_trademap.pdf).
- Diewert, W. E. (2005). "Index Number Theory Using Differences Rather Than Ratios". *American Journal of Economics and Sociology* 64(1), 311–360. [doi:10.1111/j.1536-7150.2005.00365.x](https://doi.org/10.1111/j.1536-7150.2005.00365.x).
- Hidiroglou, M. A. y Berthelot, J.-M. (1986). "Statistical Editing and Imputation for Periodic Business Surveys". *Survey Methodology* 12, 73–83.
- Hoaglin, D. C., Iglewicz, B. y Tukey, J. W. (1986). "Performance of Some Resistant Rules for Outlier Labeling". *Journal of the American Statistical Association* 81(396), 991–999. [doi:10.1080/01621459.1986.10478363](https://doi.org/10.1080/01621459.1986.10478363).
- Moya, G. (2009). *Índices de Comercio Exterior*. Banco Central de Chile, presentación en el taller regional de la División de Estadística de las Naciones Unidas, Bogotá, 31 de marzo al 3 de abril de 2009. [PDF](https://unstats.un.org/UNSD/trade/WS%20Bogota09/Presentations/Item%2018%20-%20Chile.pdf).
- Silver, M. (2010). "The Wrongs and Rights of Unit Value Indices". *Review of Income and Wealth* 56(s1), S206–S223. [doi:10.1111/j.1475-4991.2010.00391.x](https://doi.org/10.1111/j.1475-4991.2010.00391.x).
- Tukey, J. W. (1977). *Exploratory Data Analysis*. Addison-Wesley.
- Vartia, Y. O. (1976). "Ideal Log-Change Index Numbers". *Scandinavian Journal of Statistics* 3, 121–126.
- UNSD (2007). *Standard Unit Values*. División de Estadística de las Naciones Unidas, noviembre de 2007, sección 2.3. [PDF](https://comtradeapi.un.org/files/v1/app/wiki/Report_on_Std_Unit_Values_2007.pdf).
- UNSD (2019). *Trade data processing and validation methodology. Joint paper of FAO, UNSD and ITC. Part: UN Comtrade*, versión 6, 17 de junio de 2019, sección I. [PDF](https://comtradeapi.un.org/files/v1/app/wiki/UNSD_Method_trade_data_processing_v6-17_Jun_2019.pdf).
