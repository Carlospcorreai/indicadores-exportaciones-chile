# Proyecto: indicadores de exportaciones de Chile con datos de Aduanas

Estamos en plan mode. Investiga, hazme las preguntas necesarias y entrégame un plan por fases para aprobar. No escribas código todavía.

## Objetivo
Construir un proceso reproducible que descargue, limpie y valide los datos de operaciones de salida del Servicio Nacional de Aduanas, y que calcule indicadores de exportaciones actualizables cada mes.

## Uso previsto
El proyecto servirá para investigación y formará parte de mi portafolio. El plan debe cubrir ambos usos:
- Investigación: propón entre 3 y 5 preguntas de investigación que estos datos puedan responder, para que yo elija. Para cada una indica indicadores, período, método y limitaciones.
- Metodología: contempla un documento con fuentes, definiciones, filtros, fórmulas, decisiones de limpieza y limitaciones.
- Reproducibilidad: otra persona debe poder obtener los mismos resultados desde los archivos originales. Incluye versiones de dependencias, fecha de descarga y suma de verificación de cada archivo, y un comando único de ejecución.
- Portafolio: contempla un README claro (problema, datos, método, resultados, limitaciones y cómo ejecutarlo) y unas pocas visualizaciones que respondan las preguntas elegidas, con título, unidades y fuente.
- Publicación: revisa las condiciones de uso de los datos y propón qué subir al repositorio. Si los archivos son muy pesados, publica el proceso de descarga y una muestra.

## Fuente
- Página: https://www.aduana.cl/base-de-datos-operaciones-de-salida/aduana/2024-11-12/153724.html
- Datos mensuales, en archivos anuales de 2002 a 2026. El de 2026 se llama `salida_da_01al11_2026.zip`, lo que sugiere enero a noviembre.
- Los formatos (.zip, .rar, .csv) y los nombres cambian según el año. Obtén los enlaces desde la página, sin suponer un patrón.
- Códigos y descripciones: `tablas_de_codigos_v2_0.xlsx`, enlazado en la misma página.
- La base incluye operaciones que no son exportaciones. Según Aduanas, para obtener solo exportaciones hay que filtrar los tipos de operación 200, 201, 202, 203, 204, 205, 206, 207, 210, 211, 212, 213 y 216.

## Verificar antes de calcular
La estructura interna de los archivos aún no se ha revisado. Si plan mode no te permite descargarlos, deja esta verificación como fase 1 y marca como supuesto todo lo que dependa de ella.
1. Separador, codificación, separador decimal, encabezados y nombres de columnas, y sus cambios entre años.
2. Qué representa cada fila (documento o ítem) y qué montos se repiten entre ítems de un mismo documento, para no sumar dos veces.
3. Moneda y unidad de los valores FOB, y unidades de peso y cantidad.
4. Tratamiento de anulaciones, modificaciones, duplicados y valores faltantes.
5. Cambios del código arancelario entre versiones del Sistema Armonizado que afecten las series largas.
6. Si existe algún identificador de exportador. Si no existe, descarta los indicadores por empresa.

## Indicadores propuestos
- Valor FOB y peso: mensual, acumulado del año y variación a 12 meses.
- Valor unitario (FOB por kg) por producto.
- Ranking y participación por producto (capítulo, partida y código completo), país de destino, región de origen, aduana y vía de transporte.
- Exportaciones cobre y no cobre, con la definición de códigos documentada.
- Concentración por producto y destino (índice Herfindahl-Hirschman).
- Descomposición de la variación anual en efecto precio y efecto cantidad.
- Productos y destinos nuevos o discontinuados.

Para cada uno incluye fórmula, campos usados, filtros y limitaciones. Indica cuáles no se pueden calcular con los campos disponibles y cuáles responden a cada pregunta de investigación.

## Criterios técnicos
- Propón el stack y justifícalo. Mi punto de partida es Python, DuckDB y Parquet, por el volumen de datos.
- Conserva los archivos originales sin modificar y separa datos crudos, limpios e indicadores.
- La actualización mensual debe poder repetirse sin duplicar registros.
- Parte con un piloto de un año completo y extiende la serie después de validarlo.
- Incluye pruebas automáticas y compara los totales anuales con cifras oficiales de Aduanas o del Banco Central. Explica las diferencias y no ajustes datos para que calcen.
- No inventes nombres de campos, códigos ni cifras.

## Pregúntame antes de cerrar el plan
- Cuál de las preguntas de investigación propuestas elijo.
- Período, sectores, productos o regiones prioritarios.
- Formato de salida: dashboard, Excel, informe o base consultable.
- Dónde se ejecutará y si la actualización debe ser automática.

## Entregable
Un plan con: preguntas de investigación propuestas, hallazgos y supuestos separados, arquitectura y estructura de carpetas, modelo de datos, ficha de indicadores, metodología y limitaciones, fases con criterio de término, plan de validación y reproducibilidad, presentación para portafolio, riesgos y decisiones pendientes.
