"""Fase 4 de CRISP-ML(Q): evaluación final en el conjunto de prueba.

Ejecutar desde la carpeta del proyecto:
    .venv/Scripts/python scripts/fase4_evaluacion.py

Es la ÚNICA evaluación con la partición de prueba, y con ella no se elige nada.
El modelo, los umbrales y el criterio de éxito ya están fijados (fases 1 y 3) y
no se cambian después de ver este resultado. (La prueba se vuelve a leer solo
para comprobar que el sitio calcula igual que Python y para los casos
precargados, elegidos con una regla fijada antes.) El script es determinista.

Genera:
  reports/fase4_evaluacion.json     métricas, matriz de confusión, criterio y pruebas
  reports/figs/fase4_niveles.png    abandono real en cada nivel de recomendación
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
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "data.csv"
PART = ROOT / "data" / "processed" / "particiones.json"
PREP = ROOT / "reports" / "fase2_preparacion.json"
MOD = ROOT / "reports" / "fase3_modelado.json"
MODEL = ROOT / "models" / "modelo.joblib"
OUT_JSON = ROOT / "reports" / "fase4_evaluacion.json"
OUT_FIG = ROOT / "reports" / "figs" / "fase4_niveles.png"

RECALL_CRITERIO = 0.75
INS, APR = "Curricular units 1st sem (enrolled)", "Curricular units 1st sem (approved)"

df = pd.read_csv(RAW, encoding="utf-8-sig")
y = (df["Target"] == "Dropout").astype(int).values
part = json.loads(PART.read_text(encoding="utf-8"))
prep = json.loads(PREP.read_text(encoding="utf-8"))
mod = json.loads(MOD.read_text(encoding="utf-8"))
# models/modelo.joblib lo genera nuestro propio script de la fase 3 en esta misma carpeta
# (no viene de afuera), por eso es seguro cargarlo con joblib.
art = joblib.load(MODEL)
modelo, escalador, VARS, u1, u2 = art["modelo"], art["escalador"], art["variables"], art["u1"], art["u2"]

pruebas = []


def prueba(descripcion, ok, detalle=""):
    pruebas.append({"prueba": descripcion, "ok": bool(ok), "detalle": detalle})


def es(x, dec=3):
    return f"{x:.{dec}f}".replace(".", ",")


huella = hashlib.sha256(json.dumps([part["entrenamiento"], part["validacion"], part["prueba"]]).encode()).hexdigest()
prueba("Se usan exactamente las particiones de la fase 2", huella == prep["huella_particiones"], f"huella {huella[:12]}…")
prueba("El modelo cargado es el de la fase 3 (mismos umbrales e intercepto)",
       u1 == mod["u1"] and np.isclose(modelo.intercept_[0], mod["intercepto"]), f"u₁ = {es(u1, 2)}, u₂ = {es(u2, 2)}")

tst = np.array(part["prueba"])
X_tst, y_tst = df.iloc[tst][VARS], y[tst]
p_tst = modelo.predict_proba(escalador.transform(X_tst))[:, 1]
pred = (p_tst >= u1).astype(int)
base = ((X_tst[INS].values == 0) | (X_tst[APR].values < X_tst[INS].values / 2)).astype(int)


def metricas(y_real, y_pred, prob=None):
    tn, fp, fn, tp = confusion_matrix(y_real, y_pred, labels=[0, 1]).ravel()
    m = {"vp": int(tp), "fn": int(fn), "fp": int(fp), "vn": int(tn),
         "recall": float(recall_score(y_real, y_pred)), "precision": float(precision_score(y_real, y_pred)),
         "f1": float(f1_score(y_real, y_pred)), "exactitud": float((y_real == y_pred).mean()),
         "marcados_pct": float(100 * y_pred.mean())}
    if prob is not None:
        m["auc"] = float(roc_auc_score(y_real, prob))
    return m


m_mod = metricas(y_tst, pred, p_tst)
m_base = metricas(y_tst, base)

# Comprobaciones de que las métricas están bien calculadas
prueba("La matriz de confusión suma los 664 estudiantes de prueba",
       m_mod["vp"] + m_mod["fn"] + m_mod["fp"] + m_mod["vn"] == len(tst), f"{m_mod['vp']} + {m_mod['fn']} + "
       f"{m_mod['fp']} + {m_mod['vn']} = {len(tst)}")
prueba("El recall calculado a mano coincide con scikit-learn",
       np.isclose(m_mod["vp"] / (m_mod["vp"] + m_mod["fn"]), m_mod["recall"]), f"{m_mod['vp']} / {m_mod['vp'] + m_mod['fn']}")
prueba("La precisión calculada a mano coincide con scikit-learn",
       np.isclose(m_mod["vp"] / (m_mod["vp"] + m_mod["fp"]), m_mod["precision"]), f"{m_mod['vp']} / {m_mod['vp'] + m_mod['fp']}")
prueba("Todas las probabilidades están entre 0 y 1", (p_tst >= 0).all() and (p_tst <= 1).all(),
       f"mín {es(p_tst.min())}, máx {es(p_tst.max())}")

# ---------------------------------------------------------------------------
# Criterio de éxito (fijado el 08/12/2026 21:54)
# ---------------------------------------------------------------------------
cond1 = m_mod["recall"] >= RECALL_CRITERIO
cond2 = m_mod["f1"] > m_base["f1"]
criterio = {
    "recall_modelo": m_mod["recall"], "recall_minimo": RECALL_CRITERIO, "cumple_recall": bool(cond1),
    "f1_modelo": m_mod["f1"], "f1_referencia": m_base["f1"], "cumple_f1": bool(cond2),
    "cumple": bool(cond1 and cond2),
}

# ---------------------------------------------------------------------------
# Niveles de recomendación en prueba
# ---------------------------------------------------------------------------
niveles = []
for nombre, lo, hi in [("Seguimiento regular", 0, u1), ("Tutoría preventiva", u1, u2), ("Intervención prioritaria", u2, 1.01)]:
    mask = (p_tst >= lo) & (p_tst < hi)
    niveles.append({"nivel": nombre, "estudiantes": int(mask.sum()), "pct": float(100 * mask.mean()),
                    "abandonos": int(y_tst[mask].sum()), "abandono_real_pct": float(100 * y_tst[mask].mean())})
prueba("Cada estudiante de prueba queda en exactamente un nivel", sum(n["estudiantes"] for n in niveles) == len(tst),
       " + ".join(str(n["estudiantes"]) for n in niveles) + f" = {len(tst)}")

# Calibración por tramos (¿la probabilidad dice la verdad?)
tramos = []
for lo, hi in [(0, 0.1), (0.1, 0.3), (0.3, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01)]:
    mask = (p_tst >= lo) & (p_tst < hi)
    if mask.any():
        tramos.append({"desde": lo, "hasta": min(hi, 1.0), "estudiantes": int(mask.sum()),
                       "prob_media_pct": float(100 * p_tst[mask].mean()), "abandono_real_pct": float(100 * y_tst[mask].mean())})

# Revisión de equidad (el modelo no ve el género; se usa solo para revisar)
equidad = []
for valor, nombre in [(0, "Mujeres"), (1, "Hombres")]:
    mask = df.iloc[tst]["Gender"].values == valor
    mm = metricas(y_tst[mask], pred[mask])
    equidad.append({"grupo": nombre, "estudiantes": int(mask.sum()), "abandono_real_pct": float(100 * y_tst[mask].mean()),
                    "recall": mm["recall"], "precision": mm["precision"], "marcados_pct": mm["marcados_pct"]})

# ---------------------------------------------------------------------------
# Gráfico: abandono real por nivel (prueba)
# ---------------------------------------------------------------------------
AZUL, TEXTO, TEXTO2, GRID = "#257de0", "#191919", "#666666", "#e6e6e6"
fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=200)
etq = [f"{n['nivel']}\n({n['estudiantes']} estudiantes)" for n in niveles]
vals = [n["abandono_real_pct"] for n in niveles]
barras = ax.barh(etq[::-1], vals[::-1], color=AZUL, height=0.55)
for b, v, n in zip(barras, vals[::-1], niveles[::-1]):
    ax.text(v + 1.2, b.get_y() + b.get_height() / 2, f"{es(v, 1)} %  ({n['abandonos']} de {n['estudiantes']})",
            va="center", fontsize=8.5, color=TEXTO)
ax.set_xlim(0, 105)
ax.set_xticks([0, 20, 40, 60, 80, 100])
ax.set_xticklabels([f"{t} %" for t in [0, 20, 40, 60, 80, 100]])
ax.tick_params(labelsize=8.5, colors=TEXTO, length=0)
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for lado in ["top", "right", "left", "bottom"]:
    ax.spines[lado].set_visible(False)
fig.text(0.01, 0.97, "¿Cuántos abandonaron realmente en cada nivel? (conjunto de prueba)", fontsize=10.5, color=TEXTO,
         va="top")
fig.text(0.01, 0.89, f"Promedio general de abandono en prueba: {es(100 * y_tst.mean(), 1)} %", fontsize=8.5, color=TEXTO2,
         va="top")
fig.tight_layout(rect=(0, 0, 1, 0.84))
fig.savefig(OUT_FIG)
plt.close(fig)

resumen = {
    "nota": "Única evaluación en la partición de prueba. Nada se ajustó después de ver estos resultados.",
    "estudiantes_prueba": int(len(tst)), "abandono_real_pct": float(100 * y_tst.mean()),
    "u1": u1, "u2": u2,
    "modelo": m_mod, "referencia": m_base, "criterio": criterio,
    "niveles": niveles, "calibracion": tramos, "equidad_genero": equidad,
    "pruebas": pruebas, "pruebas_ok": all(p["ok"] for p in pruebas),
}
OUT_JSON.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

print("Modelo:", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in m_mod.items()})
print("Referencia:", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in m_base.items()})
print("Criterio:", criterio)
for n in niveles:
    print(n)
print("Calibración:", tramos)
print("Equidad:", equidad)
for p in pruebas:
    print(("OK   " if p["ok"] else "FALLA"), p["prueba"], "->", p["detalle"])
print("Todas las pruebas OK:", resumen["pruebas_ok"])
