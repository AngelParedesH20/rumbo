"""Fase 3 de CRISP-ML(Q): modelado.

Ejecutar desde la carpeta del proyecto:
    .venv/Scripts/python scripts/fase3_modelado.py

Aplica las reglas fijadas de antemano en docs/REGLAS_FASE3.md. Usa solo
entrenamiento (para ajustar) y validación (para elegir). La prueba no se toca.

Genera:
  models/modelo.joblib              modelo entrenado, escalador, variables y umbrales
  reports/fase3_modelado.json       elección de C, umbrales, comparación y pruebas
  reports/figs/fase3_umbral.png     recall y F1 de validación según el umbral
"""

from pathlib import Path
import hashlib
import json
import sys

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, log_loss, precision_score, recall_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "data.csv"
PART = ROOT / "data" / "processed" / "particiones.json"
PREP = ROOT / "reports" / "fase2_preparacion.json"
OUT_MODEL = ROOT / "models" / "modelo.joblib"
OUT_JSON = ROOT / "reports" / "fase3_modelado.json"
OUT_FIG = ROOT / "reports" / "figs" / "fase3_umbral.png"

SEMILLA = 42
GRILLA_C = [0.001, 0.01, 0.1, 1, 10, 100]
EMPATE_LOGLOSS = 0.001
UMBRALES = np.round(np.arange(0.01, 1.00, 0.01), 2)
RECALL_MIN_VAL = 0.80
U2 = 0.50
INS, APR = "Curricular units 1st sem (enrolled)", "Curricular units 1st sem (approved)"

df = pd.read_csv(RAW, encoding="utf-8-sig")
y = (df["Target"] == "Dropout").astype(int).values
part = json.loads(PART.read_text(encoding="utf-8"))
prep = json.loads(PREP.read_text(encoding="utf-8"))
VARS = prep["seleccionadas"]

pruebas = []


def prueba(descripcion, ok, detalle=""):
    pruebas.append({"prueba": descripcion, "ok": bool(ok), "detalle": detalle})


def es(x, dec=3):
    return f"{x:.{dec}f}".replace(".", ",")


huella = hashlib.sha256(json.dumps([part["entrenamiento"], part["validacion"], part["prueba"]]).encode()).hexdigest()
prueba("Se usan exactamente las particiones de la fase 2", huella == prep["huella_particiones"], f"huella {huella[:12]}…")

ent, val = np.array(part["entrenamiento"]), np.array(part["validacion"])
X_ent, X_val = df.iloc[ent][VARS], df.iloc[val][VARS]
y_ent, y_val = y[ent], y[val]

escalador = StandardScaler().fit(X_ent)
prueba("El escalador coincide con el de la fase 2",
       np.allclose(escalador.mean_, [v["media_ent"] for v in prep["variables_finales"]])
       and np.allclose(escalador.scale_, [v["desv_ent"] for v in prep["variables_finales"]]), "misma media y desviación")
Z_ent, Z_val = escalador.transform(X_ent), escalador.transform(X_val)


# ---------------------------------------------------------------------------
# 1. Regla de referencia (no se entrena)
# ---------------------------------------------------------------------------
def regla_referencia(X):
    ins, apr = X[INS].values, X[APR].values
    return ((ins == 0) | (apr < ins / 2)).astype(int)


def metricas(y_real, y_pred, prob=None):
    m = {
        "recall": float(recall_score(y_real, y_pred)),
        "precision": float(precision_score(y_real, y_pred, zero_division=0)),
        "f1": float(f1_score(y_real, y_pred)),
        "exactitud": float((y_real == y_pred).mean()),
        "marcados_pct": float(y_pred.mean() * 100),
    }
    if prob is not None:
        m["auc"] = float(roc_auc_score(y_real, prob))
    return m


base_val = metricas(y_val, regla_referencia(X_val))

# ---------------------------------------------------------------------------
# 2. Elección de C por log-loss en validación
# ---------------------------------------------------------------------------
grilla = []
for C in GRILLA_C:
    m = LogisticRegression(C=C, solver="lbfgs", max_iter=1000, random_state=SEMILLA).fit(Z_ent, y_ent)
    p_val = m.predict_proba(Z_val)[:, 1]
    grilla.append({"C": C, "logloss_val": float(log_loss(y_val, p_val)), "auc_val": float(roc_auc_score(y_val, p_val)),
                   "iteraciones": int(m.n_iter_[0])})
mejor_ll = min(g["logloss_val"] for g in grilla)
C_elegida = min(g["C"] for g in grilla if g["logloss_val"] - mejor_ll < EMPATE_LOGLOSS)

modelo = LogisticRegression(C=C_elegida, solver="lbfgs", max_iter=1000, random_state=SEMILLA).fit(Z_ent, y_ent)
p_val = modelo.predict_proba(Z_val)[:, 1]
p_ent = modelo.predict_proba(Z_ent)[:, 1]
prueba("El modelo converge (menos de 1000 iteraciones)", modelo.n_iter_[0] < 1000, f"{modelo.n_iter_[0]} iteraciones")
modelo2 = LogisticRegression(C=C_elegida, solver="lbfgs", max_iter=1000, random_state=SEMILLA).fit(Z_ent, y_ent)
prueba("Entrenar dos veces da exactamente los mismos coeficientes", np.array_equal(modelo.coef_, modelo2.coef_),
       "idénticos")

# ---------------------------------------------------------------------------
# 3. Umbral u1 en validación
# ---------------------------------------------------------------------------
curva = []
for u in UMBRALES:
    pred = (p_val >= u).astype(int)
    curva.append({"umbral": float(u), "recall": float(recall_score(y_val, pred)),
                  "precision": float(precision_score(y_val, pred, zero_division=0)), "f1": float(f1_score(y_val, pred))})
aptos = [c for c in curva if c["recall"] >= RECALL_MIN_VAL]
plan_b_motivos = []
if not aptos:
    plan_b_motivos.append("Ningún umbral logra recall ≥ 0,80 en validación")
    u1 = None
else:
    mejor_f1 = max(c["f1"] for c in aptos)
    u1 = min(c["umbral"] for c in aptos if c["f1"] == mejor_f1)

log_val = metricas(y_val, (p_val >= u1).astype(int), p_val) if u1 is not None else None
if log_val and not log_val["f1"] > base_val["f1"]:
    plan_b_motivos.append("El F1 de la regresión logística no supera al de la regla de referencia en validación")
prueba("u₁ cumple la regla: recall de validación ≥ 0,80", u1 is not None and log_val["recall"] >= RECALL_MIN_VAL,
       f"u₁ = {es(u1, 2)}, recall {es(log_val['recall'])}" if u1 else "sin umbral apto")
prueba("u₁ es menor que u₂ = 0,50 (los tres niveles existen)", u1 is not None and u1 < U2, f"u₁ = {es(u1, 2)}" if u1 else "")
prueba("La regresión logística supera a la regla de referencia en F1 (validación)", not plan_b_motivos,
       f"{es(log_val['f1'])} frente a {es(base_val['f1'])}" if log_val else "")
prueba("El modelo no está sobreajustado (AUC de entrenamiento y validación difieren menos de 0,05)",
       abs(roc_auc_score(y_ent, p_ent) - log_val["auc"]) < 0.05,
       f"entrenamiento {es(roc_auc_score(y_ent, p_ent))}, validación {es(log_val['auc'])}")

# Probabilidades honestas: la media de las probabilidades se parece a la tasa real
prueba("Las probabilidades están calibradas en promedio (validación, ±3 puntos)",
       abs(p_val.mean() - y_val.mean()) < 0.03, f"media predicha {es(100 * p_val.mean(), 1)} %, real {es(100 * y_val.mean(), 1)} %")

# Niveles en validación
niveles_val = []
for nombre, lo, hi in [("Seguimiento regular", 0, u1), ("Tutoría preventiva", u1, U2), ("Intervención prioritaria", U2, 1.01)]:
    mask = (p_val >= lo) & (p_val < hi)
    niveles_val.append({"nivel": nombre, "estudiantes": int(mask.sum()), "pct": float(100 * mask.mean()),
                        "abandono_real_pct": float(100 * y_val[mask].mean()) if mask.any() else None})
tasas = [n["abandono_real_pct"] for n in niveles_val]
prueba("A mayor nivel, mayor abandono real (validación)", tasas[0] < tasas[1] < tasas[2],
       " < ".join(f"{es(t, 1)} %" for t in tasas))

# ---------------------------------------------------------------------------
# 4. Coeficientes
# ---------------------------------------------------------------------------
nombres = {v["variable"]: v["nombre"] for v in prep["variables_finales"]}
coefs = []
for v, b, s in zip(VARS, modelo.coef_[0], escalador.scale_):
    coefs.append({"variable": v, "nombre": nombres[v], "coef_escalado": float(b),
                  "odds_por_desv": float(np.exp(b)), "coef_original": float(b / s)})
coefs.sort(key=lambda c: -abs(c["coef_escalado"]))

# ---------------------------------------------------------------------------
# 5. Gráfico: recall y F1 según el umbral (validación)
# ---------------------------------------------------------------------------
AZUL, NARANJA, TEXTO, TEXTO2, GRID = "#257de0", "#e8833a", "#191919", "#666666", "#e6e6e6"
fig, ax = plt.subplots(figsize=(7.6, 4.0), dpi=200)
xs = [c["umbral"] for c in curva]
ax.plot(xs, [c["recall"] for c in curva], color=AZUL, linewidth=2)
ax.plot(xs, [c["f1"] for c in curva], color=NARANJA, linewidth=2)
ax.text(0.17, 0.93, "Recall", color=AZUL, fontsize=9, fontweight="bold")
ax.text(0.86, curva[85]["f1"] + 0.05, "F1", color=NARANJA, fontsize=9, fontweight="bold")
ax.axhline(RECALL_MIN_VAL, color=TEXTO2, linestyle=(0, (4, 3)), linewidth=1)
ax.text(0.99, RECALL_MIN_VAL + 0.015, "recall mínimo en validación: 0,80", ha="right", fontsize=7.5, color=TEXTO2)
for u, etiqueta in [(u1, f"u₁ = {es(u1, 2)}"), (U2, "u₂ = 0,50")]:
    ax.axvline(u, color=TEXTO, linewidth=1)
    ax.text(u + 0.01, 0.04, etiqueta, fontsize=8.5, color=TEXTO)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1.02)
ax.set_xlabel("Umbral de probabilidad", fontsize=9, color=TEXTO2)
ax.tick_params(labelsize=8, colors=TEXTO2, length=0)
ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
ax.set_xticklabels(["0", "0,2", "0,4", "0,6", "0,8", "1"])
ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
ax.set_yticklabels(["0", "0,2", "0,4", "0,6", "0,8", "1"])
ax.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for lado in ["top", "right", "left", "bottom"]:
    ax.spines[lado].set_visible(False)
fig.text(0.01, 0.97, "Recall y F1 en validación según el umbral elegido", fontsize=10.5, color=TEXTO, va="top")
fig.tight_layout(rect=(0, 0, 1, 0.93))
fig.savefig(OUT_FIG)
plt.close(fig)

# ---------------------------------------------------------------------------
# 6. Guardar
# ---------------------------------------------------------------------------
OUT_MODEL.parent.mkdir(parents=True, exist_ok=True)
joblib.dump({"modelo": modelo, "escalador": escalador, "variables": VARS, "u1": u1, "u2": U2}, OUT_MODEL)

resumen = {
    "reglas": "docs/REGLAS_FASE3.md (fijadas el 09/12/2026 01:56)",
    "variables": VARS,
    "grilla_C": grilla,
    "C_elegida": C_elegida,
    "intercepto": float(modelo.intercept_[0]),
    "coeficientes": coefs,
    "u1": u1, "u2": U2,
    "validacion": {"modelo": log_val, "referencia": base_val},
    "auc_entrenamiento": float(roc_auc_score(y_ent, p_ent)),
    "niveles_validacion": niveles_val,
    "plan_b": {"necesario": bool(plan_b_motivos), "motivos": plan_b_motivos},
    "curva_umbral": curva,
    "pruebas": pruebas,
    "pruebas_ok": all(p["ok"] for p in pruebas),
    "versiones": {"scikit_learn": sklearn.__version__},
}
OUT_JSON.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

for g in grilla:
    print(f"C={g['C']:<7} logloss={g['logloss_val']:.4f} auc={g['auc_val']:.4f}")
print("C elegida:", C_elegida, "| u1:", u1)
print("Validación modelo:", {k: round(v, 3) for k, v in log_val.items()})
print("Validación referencia:", {k: round(v, 3) for k, v in base_val.items()})
print("Niveles:", niveles_val)
print("Coeficientes:", [(c["nombre"], round(c["coef_escalado"], 3)) for c in coefs])
print("Plan B:", plan_b_motivos or "no necesario")
for p in pruebas:
    print(("OK   " if p["ok"] else "FALLA"), p["prueba"], "->", p["detalle"])
print("Todas las pruebas OK:", resumen["pruebas_ok"])
