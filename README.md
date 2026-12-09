# Rumbo: alerta temprana de abandono universitario

Proyecto final de **Tecnologías Emergentes I (Unidad 4)** con la metodología **CRISP-ML(Q)**.

**Integrantes:** Angel Fabricio Paredes Campos y Jonatan Moreira Romero.

Al cierre del primer semestre, Rumbo estima la probabilidad de que un estudiante abandone la carrera y la traduce en una acción de tutoría: seguimiento regular, tutoría preventiva o intervención prioritaria.

- **Modelo:** regresión logística (scikit-learn) con 7 variables del 1.er semestre, la situación económica y la nota de admisión.
- **Resultado en prueba (664 estudiantes no vistos):** recall de abandono 0,845 y F1 0,771, frente a 0,676 de una regla simple. Cumple el criterio de éxito fijado antes de entrenar.
- **Sitio:** HTML, CSS y JavaScript estático. El navegador calcula el modelo sin servidor; `index.html` también abre con doble clic.

## Reproducir todo

Desde esta carpeta, con [uv](https://docs.astral.sh/uv/) y Node.js:

```
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
curl -L -o data/raw/data.csv https://archive.ics.uci.edu/static/public/697/data.csv
.venv/Scripts/python scripts/fase1_exploracion.py
.venv/Scripts/python scripts/fase2_preparacion.py
.venv/Scripts/python scripts/fase3_modelado.py
.venv/Scripts/python scripts/fase4_evaluacion.py
.venv/Scripts/python scripts/fase5_exportar.py
node verify.mjs
.venv/Scripts/python scripts/fase5_exportar.py
```

El segundo `fase5_exportar.py` incluye en el sitio el resultado de la prueba de paridad.

Cada script ejecuta sus propias pruebas y guarda sus resultados en `reports/`. Las reglas de cada fase se fijaron por escrito antes de calcular (`docs/CRITERIO_EXITO.md`, `docs/REGLAS_FASE2.md`, `docs/REGLAS_FASE3.md`).

## Datos

Realinho, V., Vieira Martins, M., Machado, J. y Baptista, L. (2021). *Predict Students' Dropout and Academic Success*. UCI Machine Learning Repository. https://doi.org/10.24432/C5MC89. Licencia CC BY 4.0.
