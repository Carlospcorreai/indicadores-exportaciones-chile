# Resultados del piloto 2024

Fecha: 22 de diciembre de 2026. Compara 2024 con 2023, en dólares corrientes. Se reproduce con `make piloto`; las tablas quedan en `data/indicadores/piloto/`, fuera de git. Los criterios se fijaron y se guardaron en git antes de calcular el índice (`METODOLOGIA_IVU.md`, sección 11).

Los índices son de valor unitario, una aproximación al precio que también refleja cambios de composición. La descomposición es contable, no causal.

## 1. Respuesta para 2023–2024

Las exportaciones subieron US$ 5.110 MM, de 96.704 a 101.815 MM.

| US$ MM | Variación | Valor unitario | Cantidad | Nuevos o discontinuados | Sin celda comparable | No descomponible |
|---|---|---|---|---|---|---|
| Cobre refinado | 11 | 1.531 | −1.530 | 0 | 11 | 0 |
| Concentrados de cobre | 7.161 | 1.502 | 4.564 | 0 | 1.095 | 0 |
| Otro cobre | −50 | 174 | −403 | 0 | 179 | 0 |
| **Total cobre** | **7.122** | **3.206** | **2.632** | **0** | **1.285** | **0** |
| **No cobre** | **−2.012** | **−4.157** | **1.833** | **−280** | **219** | **372** |
| **Total** | **5.110** | **−951** | **4.465** | **−280** | **1.504** | **372** |

- **Cobre:** subieron el valor unitario (7,4%) y la cantidad (5,9%). En cobre refinado ambos efectos se compensan; en concentrados domina la cantidad.
- **No cobre:** el litio explica casi toda la caída del valor unitario, con −3.971 de −4.157 MM. En el resto, el valor unitario casi no cambia y la cantidad aporta 1.328 MM.

## 2. Índices

2023 = 1. La cobertura es la parte del valor de bienes de 2024 que entra al cálculo.

| Subíndice | Fisher | Cantidad | PL/PP | Cobertura | Sin grupo B | Sin atípicos |
|---|---|---|---|---|---|---|
| Cobre refinado | 1,092 | 0,916 | 1,004 | 99,9% | 1,092 | 1,092 |
| Concentrados de cobre | 1,060 | 1,191 | 1,005 | 95,2% | 1,060 | 1,060 |
| Otro cobre | 1,105 | 0,796 | 1,007 | 67,6% | 1,075 | 1,110 |
| Total cobre | 1,074 | 1,059 | 1,007 | 95,5% | 1,073 | 1,074 |
| No cobre | 0,925 | 1,024 | **1,466** | 86,1% | 0,893 | 0,918 |
| No cobre sin litio | 1,011 | | 1,514 | | | 1,009 |
| Total | 0,996 | 1,045 | 1,218 | 90,9% | 1,010 | 0,997 |

"Sin grupo B" cubre solo 40% del valor de no cobre y 4,5% de otro cobre.

**El índice de cobre es estable.** Laspeyres y Paasche casi coinciden y las variantes no cambian el resultado.

**El índice de no cobre requiere cautela.** Laspeyres da 1,120 y Paasche 0,764. Sin atípicos dan 0,930 y 0,907. La distancia viene de pocas celdas con valores unitarios inverosímiles. Fisher la compensa en parte, pero la coincidencia entre 0,925 y 0,918 no garantiza que ocurra lo mismo en otros años.

## 3. Registros con valores inverosímiles

No se corrigieron. Entran al cálculo principal y salen en la variante sin atípicos.

| Registro | FOB (US$ MM) | US$ por kilo | Referencia |
|---|---|---|---|
| Alambre de cobre 74081110 a Colombia, noviembre de 2024 | 146,1 | 978 | Mediana del código: 9,5. El FOB original es 1,46, cien veces menor |
| Producto de avena 11041200 a Ecuador, mayo de 2023 | 87,7 | 675 | Mediana del código: 0,67 |
| Código 28332920 a China, enero de 2023 | 388,9 | 35 | La tabla anual revisada baja el código en 183,5 MM |

Los dos primeros parecen errores de digitación o de ajuste. Es una inferencia: Aduanas no los ha corregido en su tabla anual. Además del índice, inflan el valor exportado de esos productos.

## 4. Validación

- **2024:** el archivo coincide con la tabla mensual en todas las combinaciones de código y mes, en monto y peso.
- **2023:** difieren 71 combinaciones, sobre todo en códigos especiales que casi se compensan.
- **Tabla anual revisada:** el archivo la supera en 1,22% en 2023 y en 0,46% en 2024.

El detalle está en [`validacion.md`](validacion.md).

## 5. Sensibilidad a los ajustes tardíos

Fisher anual con tres valores FOB. A usa el archivo, B lleva cada código a la cifra oficial revisada y C usa el FOB original en ambos años.

| Eslabón | Producto | A | B | C | B − A (pp) |
|---|---|---|---|---|---|
| 2023–2024 | Cátodos | 1,092 | 1,088 | 1,080 | −0,4 |
| 2023–2024 | Concentrados | 1,060 | 1,057 | 1,024 | −0,3 |
| 2023–2024 | Cobre sin refinar | 1,115 | 1,108 | 1,071 | −0,7 |
| 2023–2024 | Total cobre | 1,074 | 1,071 | 1,047 | −0,3 |
| 2023–2024 | **Litio** | **0,363** | **0,410** | 0,337 | **+4,8** |
| 2017–2018 | Cátodos | 1,051 | 1,049 | 1,055 | −0,1 |
| 2017–2018 | Concentrados | 1,008 | 1,004 | 1,084 | −0,4 |
| 2017–2018 | **Cobre sin refinar** | **1,018** | **1,004** | 1,075 | **−1,4** |
| 2017–2018 | Total cobre | 1,028 | 1,025 | 1,070 | −0,3 |

La regla fijada antes del cálculo mantiene A si la diferencia con B no pasa de 1 punto. Se cumple en cátodos, concentrados y total cobre. **No se cumple en litio 2023–2024 ni en cobre sin refinar 2017–2018**, donde se presentan ambas cifras. En litio, el efecto valor unitario pasa de −3.971 a −3.003 MM.

La variante C se aleja más porque ignora los ajustes de precio. Por eso el FOB original no sirve como reemplazo.

## 6. Riesgo del eslabón 2017–2018

| Uso | Riesgo | Evidencia |
|---|---|---|
| Índice anual de cátodos, concentrados y total cobre | **Bajo** | Diferencia de 0,1 a 0,4 puntos |
| Índice anual de cobre sin refinar | **Medio** | 1,4 puntos |
| Índices mensuales de 2018 | **Medio** | Hasta 2,4 puntos en cátodos (diciembre), 3,2 en concentrados y 6,2 en cobre sin refinar (ambos en julio) |

En concentrados, el efecto valor unitario anual es pequeño y la revisión lo reduce de 132 a 70 MM. El efecto cantidad, de unos 2.200 MM, casi no cambia.

**Límites:** B aplica la misma corrección a todos los países de un código. En 2023–2024 el factor es anual y no muestra en qué mes ocurrió la revisión, por lo que no permite evaluar los meses. B también depende de que la tabla oficial incluya todas las revisiones.

## 7. Decisiones para la fase 3

1. **Ajustes tardíos:** A como cálculo principal y B como sensibilidad en todos los años. Donde superen 1 punto de diferencia, ambas cifras juntas.
2. **No cobre:** mantener los criterios fijados y mostrar siempre el resultado con y sin atípicos, más el litio como subíndice propio.
3. **Registros inverosímiles:** listarlos por año sin corregirlos.
