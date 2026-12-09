"""Fase 5 de CRISP-ML(Q): exportar el modelo y los resultados para el sitio web.

Ejecutar desde la carpeta del proyecto:
    .venv/Scripts/python scripts/fase5_exportar.py

El sitio no tiene servidor: el navegador aplica la misma fórmula que Python
(regresión logística = sigmoide de una suma ponderada). Este script deja todo
lo que el sitio necesita:

  assets/model.json     coeficientes, escalado, umbrales y definición del formulario
  assets/report.json    todas las cifras que muestra el sitio (fases 1 a 6)
  assets/datos.js       lo mismo que los dos JSON, para que el sitio abra sin servidor
  assets/paridad.json   las 664 filas de prueba con la probabilidad de Python
  assets/figs/*.png     gráficos del informe
"""

from pathlib import Path
import hashlib
import json
import shutil
import sys

import joblib
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "data.csv"
PART = ROOT / "data" / "processed" / "particiones.json"
REP = ROOT / "reports"
ASSETS = ROOT / "assets"
INTEGRANTES = ROOT / "docs" / "integrantes.txt"

eda = json.loads((REP / "fase1_eda.json").read_text(encoding="utf-8"))
prep = json.loads((REP / "fase2_preparacion.json").read_text(encoding="utf-8"))
mod = json.loads((REP / "fase3_modelado.json").read_text(encoding="utf-8"))
ev = json.loads((REP / "fase4_evaluacion.json").read_text(encoding="utf-8"))
dic = json.loads((ASSETS / "diccionario.json").read_text(encoding="utf-8"))
part = json.loads(PART.read_text(encoding="utf-8"))

# models/modelo.joblib lo genera nuestro script de la fase 3 en esta carpeta: es seguro cargarlo.
art = joblib.load(ROOT / "models" / "modelo.joblib")
modelo, escalador, VARS, U1, U2 = art["modelo"], art["escalador"], art["variables"], art["u1"], art["u2"]

df = pd.read_csv(RAW, encoding="utf-8-sig")
y = (df["Target"] == "Dropout").astype(int).values
ent, tst = np.array(part["entrenamiento"]), np.array(part["prueba"])

# ---------------------------------------------------------------------------
# 1. Definición de los campos del formulario (orden del formulario, no del modelo)
# ---------------------------------------------------------------------------
CAMPOS = {
    "Curricular units 1st sem (enrolled)": dict(
        id="inscritas", etiqueta="Materias inscritas en el 1.er semestre", tipo="numero", min=0, max=26, paso=1,
        ayuda="Cantidad de materias en que se inscribió.", grupo="Rendimiento del 1.er semestre"),
    "Curricular units 1st sem (approved)": dict(
        id="aprobadas", etiqueta="Materias aprobadas en el 1.er semestre", tipo="numero", min=0, max=26, paso=1,
        ayuda="No puede ser mayor que las inscritas.", grupo="Rendimiento del 1.er semestre"),
    "Curricular units 1st sem (grade)": dict(
        id="promedio", etiqueta="Promedio de notas del 1.er semestre", tipo="numero", min=0, max=20, paso=0.1,
        ayuda="Escala de 0 a 20. En los datos es el promedio de las materias aprobadas: 0 si no aprobó ninguna.",
        grupo="Rendimiento del 1.er semestre"),
    "Tuition fees up to date": dict(
        id="matricula", etiqueta="¿Tiene la matrícula al día?", tipo="binario", opciones=["No", "Sí"],
        ayuda="Pagos de matrícula al día.", grupo="Situación económica"),
    "Debtor": dict(
        id="deudor", etiqueta="¿Tiene deudas con la universidad?", tipo="binario", opciones=["No", "Sí"],
        ayuda="Deudor según el registro de la universidad.", grupo="Situación económica"),
    "Scholarship holder": dict(
        id="becado", etiqueta="¿Tiene beca?", tipo="binario", opciones=["No", "Sí"],
        ayuda="Estudiante con beca.", grupo="Situación económica"),
    "Admission grade": dict(
        id="admision", etiqueta="Nota de admisión", tipo="numero", min=0, max=200, paso=0.1,
        ayuda="Nota de ingreso a la carrera, escala de 0 a 200.", grupo="Ingreso a la carrera"),
}
assert set(CAMPOS) == set(VARS), "los campos del formulario deben ser exactamente las variables del modelo"

X_ent = df.iloc[ent][VARS]
variables_modelo = []
for i, v in enumerate(VARS):
    variables_modelo.append({
        "variable": v, "id": CAMPOS[v]["id"],
        "media": float(escalador.mean_[i]), "desviacion": float(escalador.scale_[i]),
        "coeficiente": float(modelo.coef_[0][i]),
    })
formulario = []
for v, c in CAMPOS.items():
    s = X_ent[v]
    campo = {**c, "variable": v, "rango_entrenamiento": [float(s.min()), float(s.max())]}
    campo["valor_inicial"] = int(s.median()) if c["tipo"] == "binario" or c["paso"] == 1 else round(float(s.median()), 1)
    formulario.append(campo)

model_json = {
    "nombre": "Rumbo: alerta temprana de abandono universitario",
    "algoritmo": "Regresión logística (scikit-learn)",
    "formula": "p = 1 / (1 + e^-(intercepto + Σ coeficiente_i · (x_i − media_i) / desviación_i))",
    "intercepto": float(modelo.intercept_[0]),
    "variables": variables_modelo,
    "umbrales": {"u1": U1, "u2": U2},
    "niveles": [
        {"id": "regular", "nombre": "Seguimiento regular", "riesgo": "Riesgo bajo", "desde": 0, "hasta": U1},
        {"id": "preventiva", "nombre": "Tutoría preventiva", "riesgo": "Riesgo medio", "desde": U1, "hasta": U2},
        {"id": "prioritaria", "nombre": "Intervención prioritaria", "riesgo": "Riesgo alto", "desde": U2, "hasta": 1},
    ],
    "formulario": formulario,
    "parametros": {"C": mod["C_elegida"], "solver": "lbfgs", "max_iter": 1000, "random_state": 42,
                   "class_weight": None},
}
model_json["huella"] = hashlib.sha256(json.dumps(model_json, sort_keys=True).encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# 2. Paridad: probabilidad de Python para cada fila de prueba
# ---------------------------------------------------------------------------
X_tst = df.iloc[tst][VARS]
p_tst = modelo.predict_proba(escalador.transform(X_tst))[:, 1]


def nivel_de(p):
    return "regular" if p < U1 else ("preventiva" if p < U2 else "prioritaria")


paridad = {
    "nota": "Filas de la partición de prueba: entradas y probabilidad calculada por scikit-learn.",
    "filas": [{"fila": int(f), "entradas": {CAMPOS[v]["id"]: float(X_tst.iloc[k][v]) for v in VARS},
               "prob_python": float(p_tst[k]), "nivel_python": nivel_de(p_tst[k])} for k, f in enumerate(tst)],
}

# ---------------------------------------------------------------------------
# 3. Casos precargados (regla fijada en docs/REGLAS_FASE3.md antes de ver la prueba)
# ---------------------------------------------------------------------------
SITUACION = {"Dropout": "Abandonó la carrera", "Enrolled": "Siguió inscrito", "Graduate": "Se graduó"}


def num_es(x, d=1):
    return (f"{x:.{d}f}" if not float(x).is_integer() else f"{int(x)}").replace(".", ",")


casos = []
for nivel in ["regular", "preventiva", "prioritaria"]:
    idx = [k for k in range(len(tst)) if nivel_de(p_tst[k]) == nivel]
    med = float(np.median(p_tst[idx]))
    k = min(idx, key=lambda k: (abs(p_tst[k] - med), int(tst[k])))
    fila = df.iloc[int(tst[k])]
    e = {CAMPOS[v]["id"]: float(fila[v]) for v in VARS}
    partes = [f"Aprobó {num_es(e['aprobadas'])} de {num_es(e['inscritas'])} " + ("materia" if e["inscritas"] == 1 else "materias")
              + (f" con promedio {num_es(e['promedio'])}" if e["aprobadas"] > 0 else "")]
    partes.append("matrícula al día" if e["matricula"] == 1 else "matrícula NO al día")
    if e["deudor"] == 1:
        partes.append("tiene deudas")
    if e["becado"] == 1:
        partes.append("tiene beca")
    casos.append({
        "nivel": nivel, "fila": int(tst[k]), "entradas": e,
        "prob_python": float(p_tst[k]), "mediana_nivel": med,
        "resumen": "; ".join(partes) + f"; nota de admisión {num_es(e['admision'])}.",
        "situacion_real": SITUACION[fila["Target"]], "abandono_real": bool(y[int(tst[k])]),
    })

# ---------------------------------------------------------------------------
# 4. Reporte para el sitio
# ---------------------------------------------------------------------------
integrantes = []
if INTEGRANTES.exists():
    integrantes = [l.strip() for l in INTEGRANTES.read_text(encoding="utf-8").splitlines() if l.strip()]

report_json = {
    "integrantes": integrantes,
    "fase1": {
        "filas": eda["filas"], "columnas": eda["columnas"], "clases": eda["clases"],
        "objetivo_binario": eda["objetivo_binario"], "n_candidatas": eda["n_candidatas"],
        "n_excluidas": eda["n_excluidas"], "pruebas": len(eda["pruebas"]), "pruebas_ok": eda["pruebas_ok"],
        "diccionario": dic,
    },
    "fase2": {
        "particiones": prep["particiones"], "fuga": prep["fuga"], "candidatas": prep["candidatas"],
        "seleccionadas": prep["seleccionadas"], "variables_finales": prep["variables_finales"],
        "pruebas": len(prep["pruebas"]), "pruebas_ok": prep["pruebas_ok"],
    },
    "fase3": {
        "grilla_C": mod["grilla_C"], "C": mod["C_elegida"], "coeficientes": mod["coeficientes"],
        "u1": mod["u1"], "u2": mod["u2"], "validacion": mod["validacion"],
        "niveles_validacion": mod["niveles_validacion"], "auc_entrenamiento": mod["auc_entrenamiento"],
        "pruebas": len(mod["pruebas"]), "pruebas_ok": mod["pruebas_ok"],
    },
    "fase4": {k: ev[k] for k in ["estudiantes_prueba", "abandono_real_pct", "modelo", "referencia", "criterio",
                                 "niveles", "calibracion", "equidad_genero"]}
             | {"pruebas": len(ev["pruebas"]), "pruebas_ok": ev["pruebas_ok"]},
    "casos": casos,
    "huella_modelo": model_json["huella"],
}
# Resultado de verify.mjs (paridad Python ↔ JavaScript). Orden: exportar, verificar y volver a exportar.
PARIDAD = REP / "fase5_paridad.json"
if PARIDAD.exists():
    par = json.loads(PARIDAD.read_text(encoding="utf-8"))
    report_json["paridad"] = {k: par[k] for k in ["filas", "diferencia_maxima", "niveles_iguales", "pruebas", "pruebas_ok", "node"]}

# ---------------------------------------------------------------------------
# 5. Escribir
# ---------------------------------------------------------------------------
ASSETS.mkdir(exist_ok=True)
(ASSETS / "model.json").write_text(json.dumps(model_json, ensure_ascii=False, indent=2), encoding="utf-8")
(ASSETS / "report.json").write_text(json.dumps(report_json, ensure_ascii=False, indent=2), encoding="utf-8")
(ASSETS / "paridad.json").write_text(json.dumps(paridad, ensure_ascii=False), encoding="utf-8")
(ASSETS / "datos.js").write_text(
    "// Generado por scripts/fase5_exportar.py. No editar a mano.\n"
    f"window.RUMBO_MODELO = {json.dumps(model_json, ensure_ascii=False)};\n"
    f"window.RUMBO_REPORTE = {json.dumps(report_json, ensure_ascii=False)};\n", encoding="utf-8")
(ASSETS / "figs").mkdir(exist_ok=True)
for f in ["fase1_distribucion_clases.png", "fase2_seleccion_variables.png", "fase3_umbral.png", "fase4_niveles.png"]:
    shutil.copy2(REP / "figs" / f, ASSETS / "figs" / f)

print("Huella del modelo:", model_json["huella"])
print("Formulario:", [(c["id"], c["valor_inicial"], c["rango_entrenamiento"]) for c in formulario])
for c in casos:
    print(f"Caso {c['nivel']}: fila {c['fila']} p={c['prob_python']:.4f} (mediana {c['mediana_nivel']:.4f}) "
          f"real={c['situacion_real']} | {c['resumen']}")
print("Integrantes:", integrantes or "(falta docs/integrantes.txt)")
