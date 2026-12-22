# Validación contra las tablas oficiales de Aduanas

Generado por `make piloto`. Los datos no se ajustan para que coincidan. Montos en US$ MM y pesos en miles de toneladas.

## Por código y mes, contra la tabla mensual

Una combinación difiere si la distancia supera US$ 1 o 1 kilo.

| Año | Medida | Combinaciones | Difieren | Archivo | Tabla | Suma absoluta |
|---|---|---|---|---|---|---|
| 2023 | monto | 34.826 | 71 | 96.704,5 | 96.704,5 | 64,4 |
| 2023 | peso | 34.802 | 71 | 64.543,9 | 64.543,9 | 0,7 |
| 2024 | monto | 35.182 | 0 | 101.814,7 | 101.814,7 | 0,0 |
| 2024 | peso | 35.158 | 0 | 65.824,9 | 65.824,9 | 0,0 |

Códigos con más diferencias en monto:

| Año | Código | Meses que difieren | Diferencia neta | Suma absoluta |
|---|---|---|---|---|
| 2023 | 99999999 | 12 | -32,2 | 32,2 |
| 2023 | 00010100 | 8 | 17,3 | 17,3 |
| 2023 | 00019900 | 12 | 14,4 | 14,4 |
| 2023 | 00090501 | 9 | 0,1 | 0,1 |
| 2023 | 00090402 | 10 | 0,1 | 0,1 |

## Cobre y litio, contra la tabla mensual por producto

| Año | Categoría | Archivo | Tabla | Diferencia |
|---|---|---|---|---|
| 2023 | Cobre | 19.889,6 | 19.889,6 | 0,00% |
| 2023 | Litio | 6.249,6 | 6.249,6 | 0,00% |
| 2023 | Minerales de cobre y sus concentrados | 23.505,4 | 23.505,4 | 0,00% |
| 2024 | Cobre | 19.850,6 | 19.850,6 | 0,00% |
| 2024 | Litio | 2.717,0 | 2.717,0 | 0,00% |
| 2024 | Minerales de cobre y sus concentrados | 30.666,7 | 30.666,7 | 0,00% |

## Total anual, contra la tabla anual revisada

La tabla anual incluye revisiones posteriores que el archivo no trae.

| Año | Archivo | Tabla | Diferencia |
|---|---|---|---|
| 2023 | 96.704,5 | 95.539,7 | 1,22% |
| 2024 | 101.814,7 | 101.350,2 | 0,46% |

Códigos con mayor diferencia contra la tabla anual:

| Año | Código | Archivo | Tabla | Diferencia |
|---|---|---|---|---|
| 2023 | 28369190 | 2.219,1 | 1.619,7 | 599,4 |
| 2023 | 28369130 | 2.905,9 | 2.485,9 | 420,1 |
| 2023 | 28332920 | 718,3 | 534,8 | 183,5 |
| 2023 | 28252011 | 987,1 | 830,1 | 157,0 |
| 2023 | 08092919 | 2.299,6 | 2.413,2 | -113,6 |
| 2024 | 26030000 | 30.666,7 | 30.547,1 | 119,6 |
| 2024 | 28369130 | 1.828,5 | 1.722,0 | 106,5 |
| 2024 | 47032100 | 1.198,2 | 1.271,1 | -72,9 |
| 2024 | 08092919 | 3.525,2 | 3.460,5 | 64,7 |
| 2024 | 28369190 | 585,1 | 521,5 | 63,6 |
