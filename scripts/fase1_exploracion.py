"""Fase 1 de CRISP-ML(Q): comprensión del negocio y de los datos.

Ejecutar desde la carpeta del proyecto:
    .venv/Scripts/python scripts/fase1_exploracion.py

Qué hace:
  1. Lee el CSV original de UCI sin modificarlo.
  2. Verifica su integridad (filas, columnas, faltantes, rangos, clases).
  3. Genera el diccionario de variables en español con el uso que tendrá cada una.
  4. Guarda el resumen en reports/fase1_eda.json, el diccionario en
     assets/diccionario.json y el gráfico de clases en reports/figs/.

En esta fase NO se mira la relación de cada variable con el objetivo: eso se hace
en la fase 2 y solo con la partición de entrenamiento, para no "espiar" la prueba.
"""

from pathlib import Path
import hashlib
import json
import sys

# La consola de Windows usa otra codificación por defecto: forzar UTF-8 para tildes y símbolos.
sys.stdout.reconfigure(encoding="utf-8")

import matplotlib

matplotlib.use("Agg")  # genera imágenes sin abrir ventanas
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "data.csv"
OUT_JSON = ROOT / "reports" / "fase1_eda.json"
OUT_DICT = ROOT / "assets" / "diccionario.json"
OUT_FIG = ROOT / "reports" / "figs" / "fase1_distribucion_clases.png"

# ---------------------------------------------------------------------------
# Diccionario de variables: nombre original -> (nombre en español, significado,
# uso en el proyecto, motivo). El uso se decide por DISEÑO (disponibilidad al
# momento de decidir y ética), no mirando los resultados del modelo.
# ---------------------------------------------------------------------------
CANDIDATA = "Candidata"
EXCL_2SEM = "Excluida: el 2.º semestre aún no existe al momento de decidir (fuga temporal)"
EXCL_SENS = "Excluida: atributo sensible (no se decide el apoyo según quién es la persona)"
EXCL_MACRO = ("Excluida: indicador económico del país compartido por grupos enteros de estudiantes "
              "(solo 10 combinaciones distintas en todo el archivo); no describe al estudiante ni permite una acción")

DICCIONARIO = [
    ("Marital Status", "Estado civil", "1 soltero, 2 casado, 3 viudo, 4 divorciado, 5 unión de hecho, 6 separado legalmente", EXCL_SENS),
    ("Application mode", "Modalidad de ingreso", "Vía de admisión del sistema portugués (18 códigos: 1.ª fase general, mayores de 23 años, estudiante internacional, traslado, etc.)",
     "Excluida: códigos propios del sistema portugués que incluyen categorías por edad y nacionalidad (atributos sensibles indirectos)"),
    ("Application order", "Orden de preferencia de la carrera", "Lugar que ocupaba la carrera en la postulación (0 = primera opción, 9 = última)", CANDIDATA),
    ("Course", "Carrera", "17 carreras de la institución (Enfermería, Gestión, Ingeniería Informática, Turismo, etc.)",
     "Excluida: carreras de una institución concreta de Portugal; el modelo no serviría para otras carreras"),
    ("Daytime/evening attendance", "Turno", "1 = diurno, 0 = nocturno", CANDIDATA),
    ("Previous qualification", "Formación previa", "Nivel de estudios previos (17 códigos del sistema educativo portugués)",
     "Excluida: códigos del sistema portugués; la nota de la formación previa ya resume el rendimiento anterior"),
    ("Previous qualification (grade)", "Nota de la formación previa", "Nota de los estudios previos (0 a 200)", CANDIDATA),
    ("Nacionality", "Nacionalidad", "21 códigos de país (portuguesa, brasileña, angoleña, etc.)", EXCL_SENS),
    ("Mother's qualification", "Nivel educativo de la madre", "Nivel de estudios de la madre (29 códigos)", EXCL_SENS),
    ("Father's qualification", "Nivel educativo del padre", "Nivel de estudios del padre (34 códigos)", EXCL_SENS),
    ("Mother's occupation", "Ocupación de la madre", "Ocupación de la madre (32 códigos)", EXCL_SENS),
    ("Father's occupation", "Ocupación del padre", "Ocupación del padre (46 códigos)", EXCL_SENS),
    ("Admission grade", "Nota de admisión", "Nota de ingreso a la carrera (0 a 200)", CANDIDATA),
    ("Displaced", "Desplazado", "1 = sí, 0 = no. La ficha de UCI no explica qué significa",
     "Excluida: su significado no está documentado; no podríamos explicarla ni derivar una acción"),
    ("Educational special needs", "Necesidades educativas especiales", "1 = sí, 0 = no", "Excluida: atributo sensible (salud o discapacidad)"),
    ("Debtor", "Deudor", "Tiene deudas (1 = sí, 0 = no)", CANDIDATA),
    ("Tuition fees up to date", "Matrícula al día", "Pagos de matrícula al día (1 = sí, 0 = no)",
     "Candidata (en la fase 2 se revisa si funciona como fuga de información)"),
    ("Gender", "Género", "1 = masculino, 0 = femenino", EXCL_SENS),
    ("Scholarship holder", "Becado", "1 = sí, 0 = no", CANDIDATA),
    ("Age at enrollment", "Edad al matricularse", "Edad en años al ingresar (la ficha la marca como dato demográfico)", EXCL_SENS),
    ("International", "Estudiante internacional", "1 = sí, 0 = no", EXCL_SENS),
    ("Curricular units 1st sem (credited)", "Materias convalidadas (1.er sem.)", "Materias reconocidas de estudios anteriores en el 1.er semestre", CANDIDATA),
    ("Curricular units 1st sem (enrolled)", "Materias inscritas (1.er sem.)", "Materias en que se inscribió en el 1.er semestre", CANDIDATA),
    ("Curricular units 1st sem (evaluations)", "Evaluaciones rendidas (1.er sem.)", "Cantidad de evaluaciones rendidas en el 1.er semestre", CANDIDATA),
    ("Curricular units 1st sem (approved)", "Materias aprobadas (1.er sem.)", "Materias aprobadas en el 1.er semestre", CANDIDATA),
    ("Curricular units 1st sem (grade)", "Promedio de notas (1.er sem.)", "Promedio de notas del 1.er semestre (escala 0 a 20)", CANDIDATA),
    ("Curricular units 1st sem (without evaluations)", "Materias sin evaluar (1.er sem.)", "Materias inscritas sin ninguna evaluación en el 1.er semestre", CANDIDATA),
    ("Curricular units 2nd sem (credited)", "Materias convalidadas (2.º sem.)", "Igual que la del 1.er semestre, para el 2.º", EXCL_2SEM),
    ("Curricular units 2nd sem (enrolled)", "Materias inscritas (2.º sem.)", "Igual que la del 1.er semestre, para el 2.º", EXCL_2SEM),
    ("Curricular units 2nd sem (evaluations)", "Evaluaciones rendidas (2.º sem.)", "Igual que la del 1.er semestre, para el 2.º", EXCL_2SEM),
    ("Curricular units 2nd sem (approved)", "Materias aprobadas (2.º sem.)", "Igual que la del 1.er semestre, para el 2.º", EXCL_2SEM),
    ("Curricular units 2nd sem (grade)", "Promedio de notas (2.º sem.)", "Igual que la del 1.er semestre, para el 2.º", EXCL_2SEM),
    ("Curricular units 2nd sem (without evaluations)", "Materias sin evaluar (2.º sem.)", "Igual que la del 1.er semestre, para el 2.º", EXCL_2SEM),
    ("Unemployment rate", "Tasa de desempleo (%)", "Tasa de desempleo del país (indicador económico)", EXCL_MACRO),
    ("Inflation rate", "Tasa de inflación (%)", "Tasa de inflación del país (indicador económico)", EXCL_MACRO),
    ("GDP", "PIB", "Indicador del producto interno bruto del país", EXCL_MACRO),
    ("Target", "Situación final", "Dropout = abandonó, Enrolled = sigue inscrito al terminar la duración normal, Graduate = se graduó",
     "Objetivo: se convierte en Abandono (1) frente a No abandono (0)"),
]

BINARIAS = ["Daytime/evening attendance", "Displaced", "Educational special needs", "Debtor",
            "Tuition fees up to date", "Gender", "Scholarship holder", "International"]
RANGOS = {  # rangos documentados en la ficha de UCI
    "Previous qualification (grade)": (0, 200),
    "Admission grade": (0, 200),
    "Curricular units 1st sem (grade)": (0, 20),
    "Curricular units 2nd sem (grade)": (0, 20),
    "Application order": (0, 9),
}

# ---------------------------------------------------------------------------
# 1. Lectura e integridad
# ---------------------------------------------------------------------------
raw_bytes = RAW.read_bytes()
df = pd.read_csv(RAW, encoding="utf-8-sig")

pruebas = []  # cada prueba: descripción, resultado y si pasó


def prueba(descripcion, ok, detalle=""):
    pruebas.append({"prueba": descripcion, "ok": bool(ok), "detalle": detalle})


def es(x):
    """Número en formato español: 4.424 y 18,875."""
    if float(x).is_integer():
        return f"{int(x):,}".replace(",", ".")
    return f"{x:g}".replace(".", ",")


prueba("El archivo tiene 4.424 filas (lo que indica la ficha de UCI)", len(df) == 4424, f"{es(len(df))} filas")
prueba("El archivo tiene 37 columnas: 36 entradas + objetivo", df.shape[1] == 37, f"{df.shape[1]} columnas")
nombres_dic = [d[0] for d in DICCIONARIO]
prueba("Las columnas coinciden exactamente con el diccionario", list(df.columns) == nombres_dic,
       "orden y nombres idénticos" if list(df.columns) == nombres_dic else str(set(df.columns) ^ set(nombres_dic)))
faltantes = int(df.isna().sum().sum())
prueba("No hay valores faltantes", faltantes == 0, f"{faltantes} faltantes")
duplicados = int(df.duplicated().sum())
prueba("No hay filas duplicadas", duplicados == 0, f"{duplicados} duplicadas")
clases = set(df["Target"].unique())
prueba("El objetivo tiene exactamente las 3 clases documentadas", clases == {"Dropout", "Enrolled", "Graduate"}, ", ".join(sorted(clases)))
for col in BINARIAS:
    vals = set(df[col].unique())
    prueba(f"'{col}' solo toma valores 0 y 1", vals <= {0, 1}, str(sorted(int(v) for v in vals)))
for col, (lo, hi) in RANGOS.items():
    mn, mx = float(df[col].min()), float(df[col].max())
    prueba(f"'{col}' está dentro de su rango documentado [{lo}, {hi}]", lo <= mn and mx <= hi, f"mín {es(mn)}, máx {es(mx)}")

# Coherencia interna del 1.er semestre (se reporta: no siempre es un error).
sem1 = "Curricular units 1st sem"
aprob_mayor_inscritas = int((df[f"{sem1} (approved)"] > df[f"{sem1} (enrolled)"]).sum())
sin_inscripcion = int((df[f"{sem1} (enrolled)"] == 0).sum())
nota_cero_con_aprobadas = int(((df[f"{sem1} (grade)"] == 0) & (df[f"{sem1} (approved)"] > 0)).sum())
prueba("Nadie aprueba más materias de las que inscribió en el 1.er semestre", aprob_mayor_inscritas == 0,
       f"{aprob_mayor_inscritas} casos")
prueba("Quien aprobó alguna materia tiene promedio mayor que 0", nota_cero_con_aprobadas == 0,
       f"{nota_cero_con_aprobadas} casos")
# Respalda la exclusión de los indicadores económicos: si fueran datos del
# estudiante, habría cientos de combinaciones distintas.
macro_comb = int(df[["Unemployment rate", "Inflation rate", "GDP"]].drop_duplicates().shape[0])
prueba("Los 3 indicadores económicos forman pocas combinaciones (≤ 20): son contexto compartido, no datos del estudiante",
       macro_comb <= 20, f"{macro_comb} combinaciones")

# ---------------------------------------------------------------------------
# 2. Distribución del objetivo (descriptiva, sobre todo el archivo)
# ---------------------------------------------------------------------------
conteo = df["Target"].value_counts()
total = int(len(df))
dist = {k: {"n": int(conteo[k]), "pct": round(100 * conteo[k] / total, 1)} for k in ["Dropout", "Enrolled", "Graduate"]}
abandono = int(conteo["Dropout"])
binario = {
    "abandono_1": {"n": abandono, "pct": round(100 * abandono / total, 1)},
    "no_abandono_0": {"n": total - abandono, "pct": round(100 * (total - abandono) / total, 1)},
}

# ---------------------------------------------------------------------------
# 3. Diccionario con rangos observados
# ---------------------------------------------------------------------------
dic_out = []
for nombre, es, significado, uso in DICCIONARIO:
    s = df[nombre]
    if nombre == "Target":
        rango = "Dropout / Enrolled / Graduate"
    elif s.nunique() <= 2:
        rango = "0 o 1"
    else:
        rango = f"{s.min():g} a {s.max():g}"
    dic_out.append({
        "variable": nombre,
        "nombre": es,
        "significado": significado,
        "rango_observado": rango,
        "valores_distintos": int(s.nunique()),
        "uso": uso,
        "grupo": ("objetivo" if nombre == "Target" else "candidata" if uso.startswith("Candidata") else "excluida"),
    })
candidatas = [d["variable"] for d in dic_out if d["grupo"] == "candidata"]

# ---------------------------------------------------------------------------
# 4. Gráfico de distribución de clases
# ---------------------------------------------------------------------------
OUT_FIG.parent.mkdir(parents=True, exist_ok=True)
etiquetas = ["Abandonó\n(Dropout)", "Sigue inscrito\n(Enrolled)", "Se graduó\n(Graduate)"]
valores = [dist[k]["n"] for k in ["Dropout", "Enrolled", "Graduate"]]
SERIE, TEXTO, TEXTO2, GRID = "#257de0", "#191919", "#666666", "#e6e6e6"
fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=200)
barras = ax.barh(etiquetas[::-1], valores[::-1], color=SERIE, height=0.55)
for b, k in zip(barras, ["Graduate", "Enrolled", "Dropout"]):
    ax.text(b.get_width() + 30, b.get_y() + b.get_height() / 2,
            f"{dist[k]['n']:,}".replace(",", ".") + f"  ({dist[k]['pct']:.1f} %)".replace(".", ","),
            va="center", fontsize=9, color=TEXTO)
ax.set_xlim(0, max(valores) * 1.28)
ax.set_xlabel("Estudiantes", fontsize=9, color=TEXTO2)
ax.tick_params(axis="both", labelsize=9, colors=TEXTO2, length=0)
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for lado in ["top", "right", "left"]:
    ax.spines[lado].set_visible(False)
ax.spines["bottom"].set_color(GRID)
ax.set_title(f"Situación final de los {total:,} estudiantes".replace(",", "."), loc="left", fontsize=11, color=TEXTO, pad=10)
fig.text(0.01, 0.01, "Para la decisión: Abandonó = 1; Sigue inscrito + Se graduó = 0. Fuente: UCI, id 697.",
         fontsize=7.5, color=TEXTO2)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(OUT_FIG)
plt.close(fig)

# ---------------------------------------------------------------------------
# 5. Guardar resultados
# ---------------------------------------------------------------------------
resumen = {
    "archivo": "data/raw/data.csv",
    "sha256": hashlib.sha256(raw_bytes).hexdigest(),
    "bytes": len(raw_bytes),
    "filas": total,
    "columnas": int(df.shape[1]),
    "entradas_originales": int(df.shape[1] - 1),
    "faltantes": faltantes,
    "duplicados": duplicados,
    "clases": dist,
    "objetivo_binario": binario,
    "sin_materias_inscritas_1er_sem": sin_inscripcion,
    "variables_candidatas": candidatas,
    "n_candidatas": len(candidatas),
    "n_excluidas": sum(d["grupo"] == "excluida" for d in dic_out),
    "pruebas": pruebas,
    "pruebas_ok": all(p["ok"] for p in pruebas),
    "versiones": {"pandas": pd.__version__, "matplotlib": matplotlib.__version__},
}
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
OUT_JSON.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
OUT_DICT.parent.mkdir(parents=True, exist_ok=True)
OUT_DICT.write_text(json.dumps(dic_out, ensure_ascii=False, indent=2), encoding="utf-8")

# Resumen en consola
print(f"Filas: {total} | Columnas: {df.shape[1]} | Faltantes: {faltantes} | Duplicados: {duplicados}")
print("Clases:", {k: f"{v['n']} ({v['pct']} %)" for k, v in dist.items()})
print("Objetivo binario:", binario)
print(f"Sin materias inscritas en 1.er sem: {sin_inscripcion}")
print(f"Candidatas ({len(candidatas)}):", candidatas)
print(f"Excluidas: {resumen['n_excluidas']}")
for p in pruebas:
    print(("OK   " if p["ok"] else "FALLA"), p["prueba"], "->", p["detalle"])
print("Todas las pruebas OK:", resumen["pruebas_ok"])
