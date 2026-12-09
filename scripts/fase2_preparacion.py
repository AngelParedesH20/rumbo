"""Fase 2 de CRISP-ML(Q): preparación de los datos.

Ejecutar desde la carpeta del proyecto:
    .venv/Scripts/python scripts/fase2_preparacion.py

Aplica las reglas fijadas de antemano en docs/REGLAS_FASE2.md:
  1. Objetivo binario: Dropout = 1; Enrolled y Graduate = 0.
  2. Partición estratificada 70/15/15 con semilla 42. La prueba se aparta primero.
  3. Revisión de fuga en las variables de pago (solo con entrenamiento).
  4. Selección de variables (solo con entrenamiento).
  5. Escalado ajustado solo con entrenamiento.

Genera:
  data/processed/particiones.json   índices de cada partición (para las fases 3 a 5)
  reports/fase2_preparacion.json    decisiones, cifras y pruebas de la fase
  reports/figs/fase2_seleccion_variables.png
"""

from pathlib import Path
import hashlib
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "data.csv"
DICC = ROOT / "assets" / "diccionario.json"
OUT_PART = ROOT / "data" / "processed" / "particiones.json"
OUT_JSON = ROOT / "reports" / "fase2_preparacion.json"
OUT_FIG = ROOT / "reports" / "figs" / "fase2_seleccion_variables.png"

SEMILLA = 42
PROP_PRUEBA = 0.15
PROP_VALIDACION = 0.15
UMBRAL_FUGA = 0.95        # regla 3
UMBRAL_SEPARACION = 0.55  # regla 4.2
UMBRAL_REDUNDANCIA = 0.80 # regla 4.3
MAX_VARIABLES = 10        # regla 4.4
SIEMPRE = ["Curricular units 1st sem (enrolled)", "Curricular units 1st sem (approved)"]  # regla 4.1
SEGUNDO_SEM = "2nd sem"

df = pd.read_csv(RAW, encoding="utf-8-sig")
dic = json.loads(DICC.read_text(encoding="utf-8"))
nombre_es = {d["variable"]: d["nombre"] for d in dic}
candidatas = [d["variable"] for d in dic if d["grupo"] == "candidata"]

pruebas = []


def prueba(descripcion, ok, detalle=""):
    pruebas.append({"prueba": descripcion, "ok": bool(ok), "detalle": detalle})


def es(x, dec=1):
    """Número con coma decimal."""
    return f"{x:.{dec}f}".replace(".", ",")


# ---------------------------------------------------------------------------
# 1. Objetivo binario
# ---------------------------------------------------------------------------
y = (df["Target"] == "Dropout").astype(int)
tasa_global = float(y.mean())

# ---------------------------------------------------------------------------
# 2. Partición estratificada: primero se aparta la prueba
# ---------------------------------------------------------------------------
def particionar(semilla):
    idx = np.arange(len(df))
    resto, prueba_idx = train_test_split(idx, test_size=PROP_PRUEBA, stratify=y, random_state=semilla)
    ent_idx, val_idx = train_test_split(resto, test_size=PROP_VALIDACION / (1 - PROP_PRUEBA),
                                        stratify=y.iloc[resto], random_state=semilla)
    return np.sort(ent_idx), np.sort(val_idx), np.sort(prueba_idx)


ent, val, tst = particionar(SEMILLA)
ent2, val2, tst2 = particionar(SEMILLA)  # misma semilla -> mismas particiones
huella = hashlib.sha256(json.dumps([ent.tolist(), val.tolist(), tst.tolist()]).encode()).hexdigest()

partes = {"entrenamiento": ent, "validacion": val, "prueba": tst}
resumen_partes = {}
for nombre, ix in partes.items():
    resumen_partes[nombre] = {
        "filas": int(len(ix)),
        "pct_filas": round(100 * len(ix) / len(df), 1),
        "abandonos": int(y.iloc[ix].sum()),
        "pct_abandono": round(100 * float(y.iloc[ix].mean()), 1),
    }

prueba("Las tres particiones no comparten estudiantes",
       not (set(ent) & set(val) or set(ent) & set(tst) or set(val) & set(tst)), "0 estudiantes compartidos")
prueba("Entre las tres cubren los 4.424 estudiantes", len(ent) + len(val) + len(tst) == len(df),
       f"{len(ent)} + {len(val)} + {len(tst)} = {len(ent) + len(val) + len(tst)}")
desv_max = max(abs(resumen_partes[n]["pct_abandono"] - 100 * tasa_global) for n in partes)
prueba("La proporción de abandono es la misma en las tres partes (±1 punto)", desv_max <= 1.0,
       " · ".join(f"{n}: {es(resumen_partes[n]['pct_abandono'])} %" for n in partes))
prueba("Con la misma semilla se obtienen exactamente las mismas particiones",
       all(np.array_equal(a, b) for a, b in [(ent, ent2), (val, val2), (tst, tst2)]), f"huella {huella[:12]}…")

X_ent, y_ent = df.iloc[ent], y.iloc[ent]

# ---------------------------------------------------------------------------
# 3. Revisión de fuga en variables de pago (solo entrenamiento)
# ---------------------------------------------------------------------------
fuga = []
for var, valor_riesgo, etiqueta in [("Tuition fees up to date", 0, "Matrícula NO al día"), ("Debtor", 1, "Deudor = sí")]:
    grupo = X_ent[var] == valor_riesgo
    tasa_riesgo = float(y_ent[grupo].mean())
    tasa_resto = float(y_ent[~grupo].mean())
    es_fuga = tasa_riesgo >= UMBRAL_FUGA
    fuga.append({
        "variable": var, "nombre": nombre_es[var], "grupo_riesgo": etiqueta,
        "estudiantes_grupo": int(grupo.sum()), "pct_grupo": round(100 * float(grupo.mean()), 1),
        "abandono_grupo": round(100 * tasa_riesgo, 1), "abandono_resto": round(100 * tasa_resto, 1),
        "fuga": bool(es_fuga), "decision": "Excluida por fuga" if es_fuga else "Se conserva",
    })
excluidas_fuga = [f["variable"] for f in fuga if f["fuga"]]
pool = [c for c in candidatas if c not in excluidas_fuga]

# ---------------------------------------------------------------------------
# 4. Selección de variables (solo entrenamiento)
# ---------------------------------------------------------------------------
tabla = []
for var in pool:
    auc = float(roc_auc_score(y_ent, X_ent[var]))
    sep = max(auc, 1 - auc)
    tabla.append({
        "variable": var, "nombre": nombre_es[var], "auc": round(auc, 4), "separacion": round(sep, 4),
        "sentido": "más alto → más abandono" if auc > 0.5 else "más alto → menos abandono",
        "obligatoria": var in SIEMPRE,
    })
info = {t["variable"]: t for t in tabla}

conservadas = [t["variable"] for t in tabla if t["obligatoria"] or t["separacion"] >= UMBRAL_SEPARACION]
for t in tabla:
    if t["variable"] not in conservadas:
        t["decision"] = "Descartada"
        t["motivo"] = f"Separa poco: {es(t['separacion'], 3)} < {es(UMBRAL_SEPARACION, 2)}"

# Redundancia
corr = X_ent[conservadas].corr().abs()
pares = sorted(((corr.loc[a, b], a, b) for i, a in enumerate(conservadas) for b in conservadas[i + 1:]), reverse=True)
pares_altos = []
for r, a, b in pares:
    if r < UMBRAL_REDUNDANCIA:
        break
    pares_altos.append({"a": a, "b": b, "r": round(float(r), 3)})
    if a not in conservadas or b not in conservadas:
        continue
    if info[a]["obligatoria"] and info[b]["obligatoria"]:
        continue
    if info[a]["obligatoria"]:
        quitar = b
    elif info[b]["obligatoria"]:
        quitar = a
    else:
        quitar = a if info[a]["separacion"] < info[b]["separacion"] else b
    otra = b if quitar == a else a
    conservadas.remove(quitar)
    info[quitar]["decision"] = "Descartada"
    info[quitar]["motivo"] = f"Redundante con «{nombre_es[otra]}» (|r| = {es(r, 2)})"

# Máximo de variables
if len(conservadas) > MAX_VARIABLES:
    libres = sorted([v for v in conservadas if not info[v]["obligatoria"]], key=lambda v: -info[v]["separacion"])
    cupo = MAX_VARIABLES - sum(info[v]["obligatoria"] for v in conservadas)
    for v in libres[cupo:]:
        conservadas.remove(v)
        info[v]["decision"] = "Descartada"
        info[v]["motivo"] = "Fuera del máximo de 10 variables"

for v in conservadas:
    info[v]["decision"] = "Seleccionada"
    info[v]["motivo"] = ("Obligatoria (con aprobadas/inscritas forma la tasa de aprobación)" if info[v]["obligatoria"]
                         and info[v]["separacion"] < UMBRAL_SEPARACION else f"Separa: {es(info[v]['separacion'], 3)}")

# Orden final: el del diccionario (el mismo orden que tendrá el formulario)
seleccionadas = [c for c in candidatas if c in conservadas]

prueba("El objetivo (Target) no está entre las variables de entrada", "Target" not in seleccionadas, "no está")
prueba("Ninguna variable del 2.º semestre está entre las entradas", not any(SEGUNDO_SEM in v for v in seleccionadas),
       "0 variables del 2.º semestre")
prueba("Todas las entradas son candidatas de la fase 1 (ningún atributo sensible ni excluido)",
       set(seleccionadas) <= set(candidatas), f"{len(seleccionadas)} de {len(candidatas)} candidatas")
prueba("Número de variables entre 2 y 10 (formulario usable)", 2 <= len(seleccionadas) <= MAX_VARIABLES,
       f"{len(seleccionadas)} variables")

# ---------------------------------------------------------------------------
# 5. Faltantes y escalado (ajustado solo con entrenamiento)
# ---------------------------------------------------------------------------
faltantes = {n: int(df.iloc[ix][seleccionadas].isna().sum().sum()) for n, ix in partes.items()}
prueba("No hay faltantes en ninguna partición", sum(faltantes.values()) == 0,
       " · ".join(f"{n}: {v}" for n, v in faltantes.items()))

escalador = StandardScaler().fit(X_ent[seleccionadas])
Z_ent = escalador.transform(X_ent[seleccionadas])
prueba("El escalador usa la media y la desviación de entrenamiento",
       np.allclose(escalador.mean_, X_ent[seleccionadas].mean().values)
       and np.allclose(escalador.scale_, X_ent[seleccionadas].std(ddof=0).values), "coinciden")
prueba("Tras escalar, entrenamiento queda con media 0 y desviación 1",
       np.allclose(Z_ent.mean(axis=0), 0, atol=1e-9) and np.allclose(Z_ent.std(axis=0), 1, atol=1e-9),
       f"máx |media| = {abs(Z_ent.mean(axis=0)).max():.1e}")

variables_finales = []
for i, v in enumerate(seleccionadas):
    s = X_ent[v]
    variables_finales.append({
        "variable": v, "nombre": nombre_es[v],
        "media_ent": float(escalador.mean_[i]), "desv_ent": float(escalador.scale_[i]),
        "min_ent": float(s.min()), "max_ent": float(s.max()),
        "binaria": bool(s.nunique() <= 2),
    })

# ---------------------------------------------------------------------------
# 6. Gráfico: capacidad de separar de cada candidata
# ---------------------------------------------------------------------------
orden = sorted(tabla, key=lambda t: t["separacion"])
AZUL, GRIS, TEXTO, TEXTO2, GRID = "#257de0", "#a6a6a6", "#191919", "#666666", "#e6e6e6"
fig, ax = plt.subplots(figsize=(7.6, 4.6), dpi=200)
for i, t in enumerate(orden):
    sel = t["decision"] == "Seleccionada"
    color = AZUL if sel else GRIS
    ax.plot([0.5, t["separacion"]], [i, i], color=color, linewidth=2, solid_capstyle="round", zorder=2)
    ax.scatter(t["separacion"], i, s=46, color=color, zorder=3, edgecolors="white", linewidths=1.5)
    ax.text(max(t["separacion"], UMBRAL_SEPARACION) + 0.008, i, es(t["separacion"], 3), va="center", fontsize=8,
            color=TEXTO)
ax.axvline(UMBRAL_SEPARACION, color=TEXTO2, linestyle=(0, (4, 3)), linewidth=1, zorder=1)
ax.text(UMBRAL_SEPARACION + 0.004, len(orden) - 0.4, "umbral 0,55", fontsize=7.5, color=TEXTO2, va="bottom")
ax.set_yticks(range(len(orden)))
ax.set_yticklabels([t["nombre"] for t in orden], fontsize=8.5, color=TEXTO)
ax.set_xlim(0.5, 1.0)
ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
ax.set_xticklabels(["0,5\n(no separa)", "0,6", "0,7", "0,8", "0,9", "1,0\n(separa todo)"], fontsize=8, color=TEXTO2)
ax.tick_params(length=0)
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for lado in ["top", "right", "left", "bottom"]:
    ax.spines[lado].set_visible(False)
fig.text(0.01, 0.97, "¿Cuánto separa cada variable a quienes abandonan? (solo entrenamiento)", fontsize=10.5,
         color=TEXTO, va="top")
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([], [], marker="o", color=AZUL, linewidth=2, label="Seleccionada"),
                   Line2D([], [], marker="o", color=GRIS, linewidth=2, label="Descartada")],
          loc="lower right", fontsize=8, frameon=False)
fig.text(0.01, 0.01, "Capacidad de separar = max(AUC, 1 − AUC) de cada variable por separado.", fontsize=7.5, color=TEXTO2)
fig.tight_layout(rect=(0, 0.03, 1, 0.93))
OUT_FIG.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT_FIG)
plt.close(fig)

# ---------------------------------------------------------------------------
# 7. Guardar
# ---------------------------------------------------------------------------
OUT_PART.parent.mkdir(parents=True, exist_ok=True)
OUT_PART.write_text(json.dumps({
    "semilla": SEMILLA, "huella": huella,
    "entrenamiento": ent.tolist(), "validacion": val.tolist(), "prueba": tst.tolist(),
}), encoding="utf-8")

resumen = {
    "reglas": "docs/REGLAS_FASE2.md (fijadas el 08/12/2026 22:14)",
    "semilla": SEMILLA,
    "abandono_global_pct": round(100 * tasa_global, 1),
    "particiones": resumen_partes,
    "huella_particiones": huella,
    "fuga": fuga,
    "candidatas": [info[t["variable"]] for t in tabla],
    "pares_correlacion_alta": pares_altos,
    "seleccionadas": seleccionadas,
    "variables_finales": variables_finales,
    "faltantes": faltantes,
    "pruebas": pruebas,
    "pruebas_ok": all(p["ok"] for p in pruebas),
    "versiones": {"scikit_learn": sklearn.__version__, "pandas": pd.__version__, "numpy": np.__version__},
}
OUT_JSON.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

print("Particiones:", {n: (r["filas"], f"{r['pct_abandono']} %") for n, r in resumen_partes.items()})
for f in fuga:
    print(f"Fuga {f['variable']}: grupo {f['grupo_riesgo']} n={f['estudiantes_grupo']} abandono {f['abandono_grupo']} % "
          f"(resto {f['abandono_resto']} %) -> {f['decision']}")
for t in sorted(tabla, key=lambda t: -t["separacion"]):
    print(f"  {t['separacion']:.3f}  {t['decision']:<12}  {t['variable']}  ({t['motivo']})")
print("Pares |r| >= 0.80:", pares_altos)
print(f"Seleccionadas ({len(seleccionadas)}):", seleccionadas)
for p in pruebas:
    print(("OK   " if p["ok"] else "FALLA"), p["prueba"], "->", p["detalle"])
print("Todas las pruebas OK:", resumen["pruebas_ok"])
