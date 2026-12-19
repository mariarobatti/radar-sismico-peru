# Radar Sísmico Perú — Proyecto final (v8.3.0)

**Desarrollo de una Data App para el monitoreo y análisis de la actividad sísmica registrada en el Perú**

Proyecto académico de Lenguaje de Ciencia de Datos II. Integra registros del Instituto Geofísico del Perú (IGP y CENSIS) con cartografía y población referencial del INEI.

## Ejecución
Consultar INSTALACION.txt. La entrega incluye los datos originales y procesados del 05/12/2026; no es necesario actualizar ni ejecutar el pipeline antes de abrir la aplicación.

Desde la carpeta del proyecto:
```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.port 8510
```

## Funcionalidades
- Inicio: indicadores y distribuciones de magnitud y profundidad.
- Últimos sismos: consulta y acceso a reportes oficiales.
- Mapa sísmico: epicentros, densidad y profundidad.
- Tendencias: análisis temporal y comparación de períodos.
- Actividad por departamento: ranking, distribución territorial y población referencial.
- Sismos históricos: consulta separada por escala de magnitud.
- Fuentes y calidad: validación, integración, atípicos, completitud y memoria.
- Actualización: consulta de fuentes recientes y reconstrucción local.

## Estructura
- app.py: aplicación principal.
- src/ingesta: lectura de catálogos y obtención de fuentes recientes.
- src/transformacion: limpieza, validación, integración, enriquecimiento y optimización.
- src/modulos: componentes de consulta y visualización.
- datos/originales: archivos de origen.
- datos/procesados: archivos para la aplicación y controles.
- datos/rechazados: registros no aceptados.
- datos/logs: bitácoras de procesamiento.
- documentacion: arquitectura y evidencias técnicas (incluye diagnostico_v6.xlsx porque el módulo de calidad consulta ese nombre).
- tests: pruebas del código.
- assets y .streamlit: recursos visuales y configuración.

## Reproducción
Reconstrucción local: `python -m src.pipeline`.
Actualización de fuentes recientes: `python -m src.pipeline --actualizar`.
Los catálogos Excel se incorporan manualmente. La extracción web requiere conexión a Internet, Chrome y un ChromeDriver compatible; la alternativa de lista anual mediante API es experimental.
Para ejecutar pruebas, instalar requirements-dev.txt y utilizar `python -m pytest -q tests`.

## Alcance
Los registros provisionales se identifican y los casos ambiguos permanecen fuera de la base consolidada. Los valores atípicos se conservan. La población del INEI es referencial, no una estimación de personas afectadas. El aplicativo no es un sistema de alerta temprana.


## Guía práctica de desarrollo y comprobación
Abrir `Radar_Sismico_Peru_Laboratorio.ipynb` desde la raíz en VS Code con la extensión Jupyter y el intérprete de Python del proyecto. Si es necesario, instalar `python -m pip install ipykernel`. El notebook importa las funciones reales, analiza los originales locales sin sobrescribirlos, comprueba los resultados con `head()`, conteos, faltantes y aserciones, y reproduce ejemplos de los gráficos. El corte esperado es 05/12/2026. No ejecutar --actualizar antes de comparar las cifras. El informe final, sección 3.2.10, describe la secuencia de construcción.

Orden de desarrollo:
1. Crear las carpetas src/ingesta, src/transformacion, src/modulos, datos/originales, datos/procesados, datos/rechazados, datos/logs, assets, documentacion y tests. Crear __init__.py en los paquetes.
2. Crear requirements.txt y src/config.py para dependencias, rutas relativas, constantes y direcciones de fuentes.
3. Crear repositorio.py, api_arcgis.py, web_scraping.py y api_censis.py en src/ingesta. Incorporar los Excel y GeoPackage de origen. Para repetir el corte, copiar también los CSV/JSON incluidos.
4. Crear limpieza.py, validacion.py, integracion.py y evidencias.py, con funciones para preparar y controlar los registros; crear enriquecimiento.py, ubicacion.py y calidad_avanzada.py para el enriquecimiento y diagnóstico.
5. Crear src/pipeline.py para coordinar las siete etapas. Ejecutar python -m src.pipeline con las fuentes locales.
6. Crear utilidades.py y seleccion.py para cargar y filtrar Parquet; desarrollar las ocho ventanas en src/modulos y conectarlas mediante app.py, assets/estilos.css y .streamlit/config.toml.
7. Ejecutar el notebook y verificar los resultados antes de abrir la app. Ejecutar las pruebas y registrar evidencias. El código completo está en los archivos de la entrega; los ejemplos del notebook son guías de comprobación y diseño.

Resultados esperados del corte: 39,253 registros por fuente; 39,251 aceptados; 26,777 eventos consolidados (867 provisionales); 88 reportes pendientes; 0 duplicados internos. Se comprobó de forma independiente la ingesta, limpieza, validación e integración de los originales; la ejecución completa del notebook y de Streamlit en otro equipo permanece pendiente.
