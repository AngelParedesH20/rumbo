"""Genera el informe Word del proyecto a partir del documento original del docente.

Ejecutar desde la carpeta del proyecto:
    .venv/Scripts/python scripts/informe_word.py

- Base (no se modifica): docs/fuente/TEMI - Proyecto final (original).docx
- Resultado:             docs/TEMI - Proyecto final (Rumbo).docx

El texto del docente se conserva intacto. Al final se agrega la sección
"Desarrollo del proyecto" con el procedimiento, los resultados y las pruebas de
cada fase terminada. Los números se leen de los archivos que generan los
scripts (reports/*.json, assets/*.json), no se escriben a mano.

Integrantes: escribir un nombre por línea en docs/integrantes.txt. Si el archivo
existe, se completa la celda "Nombres" del encabezado. Así los nombres no se
pierden cuando el informe se vuelve a generar.
"""

from copy import deepcopy
from pathlib import Path
import json

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "docs" / "fuente" / "TEMI - Proyecto final (original).docx"
OUT = ROOT / "docs" / "TEMI - Proyecto final (Rumbo).docx"
INTEGRANTES = ROOT / "docs" / "integrantes.txt"

EDA = json.loads((ROOT / "reports" / "fase1_eda.json").read_text(encoding="utf-8"))
DIC = json.loads((ROOT / "assets" / "diccionario.json").read_text(encoding="utf-8"))
FIG_CLASES = ROOT / "reports" / "figs" / "fase1_distribucion_clases.png"
PREP = json.loads((ROOT / "reports" / "fase2_preparacion.json").read_text(encoding="utf-8"))
FIG_SELECCION = ROOT / "reports" / "figs" / "fase2_seleccion_variables.png"
MODL = json.loads((ROOT / "reports" / "fase3_modelado.json").read_text(encoding="utf-8"))
EVAL = json.loads((ROOT / "reports" / "fase4_evaluacion.json").read_text(encoding="utf-8"))
PARI = json.loads((ROOT / "reports" / "fase5_paridad.json").read_text(encoding="utf-8"))
REPO = json.loads((ROOT / "assets" / "report.json").read_text(encoding="utf-8"))
MODJ = json.loads((ROOT / "assets" / "model.json").read_text(encoding="utf-8"))
FIG_UMBRAL = ROOT / "reports" / "figs" / "fase3_umbral.png"
FIG_NIVELES = ROOT / "reports" / "figs" / "fase4_niveles.png"

GRIS_ENCABEZADO = "F2F2F2"  # mismo sombreado que las tablas del docente
VERDE_OK = RGBColor(0x00, 0x6B, 0x2D)
TEXTO_SEC = RGBColor(0x59, 0x59, 0x59)


def num(n):
    """Número con separador de miles español (4.424)."""
    return f"{n:,}".replace(",", ".")


def pct(x):
    return f"{x:.1f}".replace(".", ",") + " %"


doc = Document(BASE)

# ---------------------------------------------------------------------------
# Numeración: listas con viñetas (numId 5 del documento original) y listas
# numeradas nuevas que reinician en 1 (basadas en la definición decimal original).
# ---------------------------------------------------------------------------
numbering = doc.part.numbering_part.element
BULLET_NUM_ID = 5
DECIMAL_ABSTRACT_ID = 1


def nueva_lista_numerada():
    ids = [int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))]
    nuevo = max(ids) + 1
    el = OxmlElement("w:num")
    el.set(qn("w:numId"), str(nuevo))
    abs_id = OxmlElement("w:abstractNumId")
    abs_id.set(qn("w:val"), str(DECIMAL_ABSTRACT_ID))
    el.append(abs_id)
    override = OxmlElement("w:lvlOverride")
    override.set(qn("w:ilvl"), "0")
    start = OxmlElement("w:startOverride")
    start.set(qn("w:val"), "1")
    override.append(start)
    el.append(override)
    numbering.append(el)
    return nuevo


def aplicar_numeracion(p, num_id):
    pPr = p._p.get_or_add_pPr()
    numPr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl")
    ilvl.set(qn("w:val"), "0")
    nid = OxmlElement("w:numId")
    nid.set(qn("w:val"), str(num_id))
    numPr.append(ilvl)
    numPr.append(nid)
    pPr.insert(0, numPr) if pPr.find(qn("w:pStyle")) is None else pPr.find(qn("w:pStyle")).addnext(numPr)


# ---------------------------------------------------------------------------
# Bloques de texto con el mismo estilo del documento del docente
# ---------------------------------------------------------------------------
def parrafo(texto="", negrita=False, tam=None, alin=WD_ALIGN_PARAGRAPH.JUSTIFY, color=None, cursiva=False):
    p = doc.add_paragraph(style="Normal")
    p.alignment = alin
    if texto:
        agregar_runs(p, texto, negrita, tam, color, cursiva)
    return p


def agregar_runs(p, texto, negrita=False, tam=None, color=None, cursiva=False):
    """Admite **negritas** dentro del texto."""
    partes = texto.split("**")
    for i, parte in enumerate(partes):
        if not parte:
            continue
        r = p.add_run(parte)
        r.bold = negrita or (i % 2 == 1)
        r.italic = cursiva
        if tam:
            r.font.size = tam
        if color is not None:
            r.font.color.rgb = color
    return p


def titulo_seccion(texto):
    """Como 'Objetivo', 'Instrucciones'...: Normal, negrita, 16 pt."""
    p = parrafo(texto, negrita=True, tam=Pt(16))
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(12)
    return p


def subtitulo(texto):
    p = parrafo(texto, negrita=True, tam=Pt(12.5))
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(8)
    return p


def vinetas(items):
    for t in items:
        p = doc.add_paragraph(style="List Paragraph")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        aplicar_numeracion(p, BULLET_NUM_ID)
        agregar_runs(p, t)


def numerada(items):
    nid = nueva_lista_numerada()
    for t in items:
        p = doc.add_paragraph(style="List Paragraph")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        aplicar_numeracion(p, nid)
        agregar_runs(p, t)


def codigo(lineas):
    """Comandos en fuente monoespaciada, en un recuadro gris claro."""
    for i, linea in enumerate(lineas):
        p = doc.add_paragraph(style="Normal")
        p.paragraph_format.space_after = Pt(0) if i < len(lineas) - 1 else Pt(8)
        p.paragraph_format.left_indent = Inches(0.25)
        sombrear_parrafo(p, "F5F5F5")
        r = p.add_run(linea)
        r.font.name = "Consolas"
        r._element.rPr.rFonts.set(qn("w:hAnsi"), "Consolas")
        r.font.size = Pt(9.5)


# El esquema de Word exige un orden fijo dentro de pPr y tcPr: el sombreado (shd)
# debe ir antes de estos elementos.
SUCESORES_SHD_PARRAFO = ["tabs", "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct", "topLinePunct",
                         "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind",
                         "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
                         "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr",
                         "pPrChange"]
SUCESORES_SHD_CELDA = ["noWrap", "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark", "headers",
                       "cellIns", "cellDel", "cellMerge", "tcPrChange"]


def insertar_shd(contenedor, color, sucesores):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    for hijo in contenedor:
        if hijo.tag in {qn(f"w:{s}") for s in sucesores}:
            hijo.addprevious(shd)
            return
    contenedor.append(shd)


def sombrear_parrafo(p, color):
    insertar_shd(p._p.get_or_add_pPr(), color, SUCESORES_SHD_PARRAFO)


def sombrear_celda(celda, color):
    insertar_shd(celda._tc.get_or_add_tcPr(), color, SUCESORES_SHD_CELDA)


def repetir_encabezado(fila):
    trPr = fila._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    trPr.append(el)


def no_partir_fila(fila):
    trPr = fila._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    trPr.append(el)


ANCHO_TEXTO = 9404  # twips: carta (12240) menos márgenes de 1418 a cada lado


def tabla(encabezados, filas, anchos_rel, tam=Pt(10), primera_col_negrita=False):
    """Tabla con el estilo de las del docente: cuadrícula y encabezado gris."""
    t = doc.add_table(rows=1, cols=len(encabezados))
    t.style = doc.tables[1].style  # "Tabla con cuadrícula" del original
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    total = sum(anchos_rel)
    anchos = [int(ANCHO_TEXTO * a / total) for a in anchos_rel]
    # cuadrícula de columnas
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), anchos):
        gc.set(qn("w:w"), str(w))
    tblPr = t._tbl.tblPr
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)
    tblW.set(qn("w:w"), str(ANCHO_TEXTO))
    tblW.set(qn("w:type"), "dxa")

    def llenar(celda, texto, negrita=False, centrado=False, color=None):
        celda.width = Emu(anchos[celda_idx[id(celda)]] * 635)
        p = celda.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if centrado else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.0
        agregar_runs(p, str(texto), negrita, tam, color)

    celda_idx = {}
    enc = t.rows[0]
    repetir_encabezado(enc)
    for i, (c, txt) in enumerate(zip(enc.cells, encabezados)):
        celda_idx[id(c)] = i
        sombrear_celda(c, GRIS_ENCABEZADO)
        llenar(c, txt, negrita=True, centrado=True)
    for fila in filas:
        r = t.add_row()
        no_partir_fila(r)
        for i, (c, val) in enumerate(zip(r.cells, fila)):
            celda_idx[id(c)] = i
            color = None
            if isinstance(val, tuple):  # (texto, color)
                val, color = val
            llenar(c, val, negrita=(primera_col_negrita and i == 0), color=color)
    doc.add_paragraph(style="Normal").paragraph_format.space_after = Pt(2)
    return t


def figura(ruta, pie, ancho=Inches(6.2)):
    p = doc.add_paragraph(style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(ruta), width=ancho)
    c = parrafo(pie, tam=Pt(9), alin=WD_ALIGN_PARAGRAPH.CENTER, color=TEXTO_SEC, cursiva=True)
    return c


def control_calidad(texto):
    p = doc.add_paragraph(style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.15)
    p.paragraph_format.right_indent = Inches(0.15)
    sombrear_parrafo(p, "EAF3EC")
    agregar_runs(p, "Control de calidad (Q). ", negrita=True, color=VERDE_OK)
    agregar_runs(p, texto)


# ---------------------------------------------------------------------------
# Encabezado: completar "Nombres" si existe docs/integrantes.txt
# ---------------------------------------------------------------------------
if INTEGRANTES.exists():
    nombres = [l.strip() for l in INTEGRANTES.read_text(encoding="utf-8").splitlines() if l.strip()]
    if nombres:
        encabezado = doc.tables[0]
        for fila in encabezado.rows:
            celdas = fila.cells
            for i, c in enumerate(celdas[:-1]):
                if c.text.strip() == "Nombres":
                    destino = celdas[i + 1]
                    destino.paragraphs[0].text = ""
                    destino.paragraphs[0].add_run(nombres[0])
                    for n in nombres[1:]:
                        destino.add_paragraph(n)

# ---------------------------------------------------------------------------
# DESARROLLO DEL PROYECTO
# ---------------------------------------------------------------------------
INICIO_AGREGADO = len(doc.paragraphs)  # todo lo que sigue es contenido nuevo
salto = doc.add_paragraph(style="Normal")
salto.add_run().add_break(WD_BREAK.PAGE)

parrafo("DESARROLLO DEL PROYECTO", negrita=True, tam=Pt(18), alin=WD_ALIGN_PARAGRAPH.CENTER)
parrafo("Rumbo: alerta temprana de abandono universitario", negrita=True, tam=Pt(14), alin=WD_ALIGN_PARAGRAPH.CENTER)
parrafo("Procedimiento, resultados y pruebas de cada fase de CRISP-ML(Q)", tam=Pt(11),
        alin=WD_ALIGN_PARAGRAPH.CENTER, color=TEXTO_SEC, cursiva=True)

tabla(["Dato", "Valor"], [
    ["Proyecto", "Rumbo: alerta temprana de abandono universitario"],
    ["Necesidad", "Detectar al cierre del 1.er semestre a los estudiantes con riesgo de abandonar la carrera, para darles tutoría a tiempo"],
    ["Tipo de modelo", "Supervisado, clasificación binaria (Abandono / No abandono)"],
    ["Algoritmo", "Regresión logística (scikit-learn)"],
    ["Conjunto de datos", "Predict Students' Dropout and Academic Success (UCI, id 697)"],
    ["Sitio web", "HTML, CSS y JavaScript estático; el modelo calcula en el navegador. Se publicará en GitHub Pages"],
    ["Exposición", "Miércoles 09/12/2026, 13:00"],
    ["Avance", "Fases 1 a 6 completadas y probadas en local. Falta publicar el sitio en GitHub Pages"],
], [1.1, 3.4], primera_col_negrita=True)

titulo_seccion("Entorno de trabajo y reproducibilidad")
parrafo("Todo el proyecto se desarrolla primero en local y se publica al final. Para que cualquiera pueda "
        "repetir el trabajo y obtener los mismos resultados, se fijaron las versiones de las herramientas:")
tabla(["Herramienta", "Versión", "Uso en el proyecto"], [
    ["Python", "3.12.15", "Lenguaje de la preparación, el entrenamiento y la evaluación"],
    ["uv", "0.12.23", "Crea el entorno aislado .venv e instala las bibliotecas"],
    ["pandas", EDA["versiones"]["pandas"], "Lectura y revisión del conjunto de datos"],
    ["scikit-learn", "1.9.1", "Entrenamiento y métricas del modelo (fases 2 a 4)"],
    ["matplotlib", EDA["versiones"]["matplotlib"], "Gráficos del informe"],
    ["Node.js", "24.10.0", "Verificación de que el sitio predice igual que Python (fase 5)"],
], [1.2, 0.8, 3.2], primera_col_negrita=True)
parrafo("Comandos para reproducir el proyecto (desde la carpeta del proyecto):")
codigo([
    "uv venv --python 3.12 .venv",
    "uv pip install --python .venv/Scripts/python.exe -r requirements.txt",
    "curl -L -o data/raw/data.csv https://archive.ics.uci.edu/static/public/697/data.csv",
    ".venv/Scripts/python scripts/fase1_exploracion.py",
    ".venv/Scripts/python scripts/fase2_preparacion.py",
    ".venv/Scripts/python scripts/fase3_modelado.py",
    ".venv/Scripts/python scripts/fase4_evaluacion.py",
    ".venv/Scripts/python scripts/fase5_exportar.py",
    "node verify.mjs",
    ".venv/Scripts/python scripts/fase5_exportar.py   (incluye en el sitio el resultado de verify.mjs)",
    ".venv/Scripts/python scripts/informe_word.py",
])

# ---------------------------------------------------------------------------
# FASE 1
# ---------------------------------------------------------------------------
cl = EDA["clases"]
bi = EDA["objetivo_binario"]

titulo_seccion("Fase 1. Comprensión del negocio y de los datos")

subtitulo("1.1 Necesidad y decisión")
parrafo("Una parte importante de los estudiantes universitarios abandona la carrera, y cuando la universidad lo "
        "nota suele ser tarde. **Rumbo** apoya a la unidad de tutoría o bienestar estudiantil en una decisión "
        "concreta: **al cierre del primer semestre, a qué estudiantes asignar tutoría y con qué prioridad.**")
vinetas([
    "**Quién decide:** la unidad de tutoría o bienestar estudiantil.",
    "**Cuándo:** al cierre del 1.er semestre, cuando ya se conocen las notas de ese semestre.",
    "**Unidad de análisis:** un estudiante.",
    "**Qué predice el modelo:** la probabilidad de que el estudiante abandone la carrera.",
    "**Acción que se deriva:** tres niveles: seguimiento regular, tutoría preventiva o intervención prioritaria.",
])

subtitulo("1.2 Criterio de éxito")
parrafo("El criterio se fijó por escrito el 08/12/2026 a las 21:54, **antes de dividir los datos y de entrenar "
        "cualquier modelo**, para que no se acomode a los resultados (archivo docs/CRITERIO_EXITO.md).")
vinetas([
    "**Métrica principal: recall de la clase Abandono.** De los estudiantes que realmente abandonaron, qué "
    "porcentaje envía el modelo a alguna intervención. Es la métrica adecuada porque el error más costoso es no "
    "detectar a un estudiante en riesgo (falso negativo).",
    f"**El modelo cumple si, en el conjunto de prueba:** (1) el recall de Abandono es **mayor o igual a 0,75** "
    "(detecta al menos 3 de cada 4 abandonos) **y** (2) su F1 es **mayor que el de una regla simple de referencia**.",
    "**Regla de referencia:** marca en riesgo a quien aprobó menos de la mitad de las materias en que se inscribió "
    "en el 1.er semestre (o no se inscribió en ninguna).",
    f"**Por qué no la exactitud:** el {pct(bi['no_abandono_0']['pct'])} de los estudiantes no abandona. Un modelo "
    f"que dijera «nadie abandona» acertaría el {pct(bi['no_abandono_0']['pct'])} de las veces sin ayudar a nadie.",
])

subtitulo("1.3 Conjunto de datos")
tabla(["Dato", "Valor"], [
    ["Nombre", "Predict Students' Dropout and Academic Success"],
    ["Origen", "UCI Machine Learning Repository, id 697. DOI: 10.24432/C5MC89"],
    ["Autores", "Realinho, Vieira Martins, Machado y Baptista (2021). Instituto Politécnico de Portalegre, Portugal"],
    ["Licencia", "Creative Commons Attribution 4.0 (CC BY 4.0)"],
    ["Qué representa cada fila", "Un estudiante de grado (carreras como enfermería, gestión, informática, turismo, entre otras)"],
    ["Filas y columnas", f"{num(EDA['filas'])} filas y {EDA['columnas']} columnas: {EDA['entradas_originales']} variables de entrada y 1 objetivo"],
    ["Contenido", "Datos conocidos al matricularse (trayectoria, demografía y situación socioeconómica), rendimiento "
                  "en el 1.er y 2.º semestre e indicadores económicos del país"],
    ["Objetivo original", "Situación al terminar la duración normal de la carrera: abandonó, sigue inscrito o se graduó"],
    ["Archivo usado", f"data.csv, descargado el 08/12/2026. Huella SHA-256: {EDA['sha256'][:16]}…"],
], [1.3, 3.7], primera_col_negrita=True)

subtitulo("1.4 Procedimiento")
numerada([
    "**Entorno.** Se creó un entorno aislado (.venv) con Python 3.12 y se instalaron las bibliotecas con versiones "
    "fijas (requirements.txt).",
    "**Descarga.** Se descargó data.csv desde la página oficial de UCI a data/raw/, sin modificarlo. Se registraron "
    "su origen, licencia, cita y huella SHA-256 (data/FUENTE.md), que permite comprobar que el archivo no cambió.",
    "**Verificación de integridad.** El script scripts/fase1_exploracion.py comprobó filas, columnas, faltantes, "
    "duplicados, clases del objetivo, valores de las variables binarias, rangos de las notas y coherencia del "
    "1.er semestre (detalle en la sección 1.7).",
    "**Distribución del objetivo.** Se contó cuántos estudiantes hay en cada clase y se definió el objetivo binario.",
    "**Diccionario de variables.** Se tradujo el significado de las 37 columnas y se decidió el uso de cada una "
    "(sección 1.6).",
    "**Decisión y criterio.** Se dejaron por escrito la decisión que se apoya y el criterio de éxito, antes de "
    "dividir los datos.",
])
parrafo("**Decisión metodológica:** en esta fase **no** se analizó la relación de cada variable con el abandono. "
        "Ese análisis se hará en la fase 2 usando solo la partición de entrenamiento, para que la evaluación final "
        "no quede influida por lo que se vio antes.")

subtitulo("1.5 Resultados")
tabla(["Situación final", "Estudiantes", "Porcentaje", "Objetivo binario"], [
    ["Abandonó (Dropout)", num(cl["Dropout"]["n"]), pct(cl["Dropout"]["pct"]), "1 = Abandono"],
    ["Sigue inscrito (Enrolled)", num(cl["Enrolled"]["n"]), pct(cl["Enrolled"]["pct"]), "0 = No abandono"],
    ["Se graduó (Graduate)", num(cl["Graduate"]["n"]), pct(cl["Graduate"]["pct"]), "0 = No abandono"],
    ["Total", num(EDA["filas"]), "100 %", f"Abandono: {pct(bi['abandono_1']['pct'])}"],
], [2.2, 1.1, 1.1, 1.6])
figura(FIG_CLASES, f"Figura 1. Distribución de la situación final de los {num(EDA['filas'])} estudiantes.")
parrafo("**Lectura de los resultados:**")
vinetas([
    f"Uno de cada tres estudiantes abandonó ({pct(cl['Dropout']['pct'])}). Las clases están desbalanceadas, por eso "
    "la métrica principal es el recall y no la exactitud.",
    "**Objetivo binario:** Abandono = 1 (Dropout) frente a No abandono = 0 (Enrolled + Graduate). La decisión es "
    "intervenir o no, y quien sigue inscrito no abandonó. No se eliminan los «Enrolled» porque al momento de decidir "
    "no se sabe quién terminará en ese grupo.",
    f"**{EDA['sin_materias_inscritas_1er_sem']} estudiantes** no se inscribieron en ninguna materia del 1.er semestre. "
    "Se tendrá en cuenta al calcular proporciones (por ejemplo, materias aprobadas sobre inscritas).",
    f"De las {EDA['entradas_originales']} variables de entrada quedan **{EDA['n_candidatas']} candidatas** y se "
    f"excluyen **{EDA['n_excluidas']}** por diseño (sección 1.6). La selección final se hará en la fase 2.",
])

subtitulo("1.6 Tabla de variables")
parrafo("Significado de cada variable y uso en el proyecto. El uso se decidió **por diseño**, sin mirar resultados: "
        "solo puede entrar al modelo lo que existe al cierre del 1.er semestre y no es un atributo sensible.")
parrafo("**Criterios de exclusión:** (a) variables del 2.º semestre: aún no existen al momento de decidir, usarlas "
        "sería fuga de información; (b) atributos sensibles: género, edad, nacionalidad, estado civil, familia o "
        "salud, porque el apoyo no debe decidirse según quién es la persona; (c) indicadores económicos del país: "
        "compartidos por grupos enteros de estudiantes (solo 10 combinaciones distintas), no describen al estudiante; (d) códigos propios del sistema portugués o sin "
        "significado documentado.", tam=Pt(10))
filas_dic = []
for d in DIC:
    uso = d["uso"]
    color = VERDE_OK if d["grupo"] == "candidata" else (RGBColor(0x1B, 0x4F, 0x9C) if d["grupo"] == "objetivo" else None)
    etiqueta = "Candidata" if d["grupo"] == "candidata" else ("Objetivo" if d["grupo"] == "objetivo" else "Excluida")
    motivo = uso.split(":", 1)[1].strip() if ":" in uso else ("" if etiqueta == "Candidata" else uso)
    if d["grupo"] == "candidata" and "(" in uso:
        motivo = uso[uso.index("(") + 1:uso.rindex(")")]
    texto_uso = f"**{etiqueta}**" + (f". {motivo[0].upper() + motivo[1:]}" if motivo else "")
    filas_dic.append([d["variable"], d["nombre"], f"{d['significado']}. Valores: {d['rango_observado']}",
                      (texto_uso, color)])
tabla(["Variable original", "Nombre en español", "Significado y valores", "Uso en el proyecto"],
      filas_dic, [1.55, 1.35, 2.3, 2.2], tam=Pt(8.5))

subtitulo("1.7 Pruebas realizadas")
ok_total = sum(p["ok"] for p in EDA["pruebas"])
parrafo(f"El script ejecuta {len(EDA['pruebas'])} pruebas automáticas sobre el archivo descargado. "
        f"Resultado: **{ok_total} de {len(EDA['pruebas'])} superadas.**")
filas_pruebas = []
for i, p in enumerate(EDA["pruebas"], 1):
    estado = ("Superada", VERDE_OK) if p["ok"] else ("Fallida", RGBColor(0xC0, 0x1C, 0x1C))
    filas_pruebas.append([str(i), p["prueba"], p["detalle"], (f"**{estado[0]}**", estado[1])])
tabla(["N.º", "Prueba", "Resultado obtenido", "Estado"], filas_pruebas, [0.4, 3.3, 1.6, 0.9], tam=Pt(9))

subtitulo("1.8 Control de calidad de la fase 1")
control_calidad(f"Se verificó que el archivo descargado coincide con la ficha de UCI ({num(EDA['filas'])} estudiantes, "
                f"{EDA['columnas']} columnas, sin faltantes ni duplicados) y que contiene, al cierre del 1.er semestre, "
                "la información académica y económica necesaria para decidir a quién asignar tutoría. La propia ficha "
                "indica que el conjunto se creó para identificar a tiempo a los estudiantes en riesgo.")

# ---------------------------------------------------------------------------
# FASE 2
# ---------------------------------------------------------------------------
pa = PREP["particiones"]
dic_por_var = {d["variable"]: d for d in DIC}
sel = PREP["seleccionadas"]
fin = PREP["variables_finales"]


def dec(x, n=3):
    return f"{x:.{n}f}".replace(".", ",")


titulo_seccion("Fase 2. Preparación de los datos")

subtitulo("2.1 Reglas fijadas antes de calcular")
parrafo("Las reglas de esta fase se escribieron el 08/12/2026 a las 22:14 (archivo docs/REGLAS_FASE2.md), **antes de "
        "calcular ninguna relación entre las variables y el abandono**. Así la selección no se acomoda a lo que "
        "convenga. Todas las decisiones se toman **solo con la partición de entrenamiento**.")
tabla(["Regla", "Qué se fijó"], [
    ["Objetivo binario", "Abandonó (Dropout) = 1; sigue inscrito o se graduó = 0"],
    ["Partición", "70 % entrenamiento, 15 % validación y 15 % prueba; estratificada por el objetivo; semilla 42. "
                  "Aleatoria, porque el archivo no tiene fecha ni año de ingreso para ordenarla en el tiempo"],
    ["Revisión de fuga", "Se excluye una variable de pago si su grupo de riesgo tiene un abandono de 95 % o más"],
    ["Selección", "Inscritas y aprobadas se conservan siempre. Las demás, si su capacidad de separar es de 0,55 o "
                  "más. Si dos se parecen demasiado (|r| ≥ 0,80), queda la que separa más. Máximo 10 variables"],
    ["Escalado", "Media 0 y desviación 1, con valores calculados solo en entrenamiento"],
], [1.2, 4.0], primera_col_negrita=True)

subtitulo("2.2 Procedimiento")
numerada([
    "**Objetivo binario.** Se convirtió la situación final en Abandono (1) y No abandono (0).",
    "**Partición.** Primero se apartó el 15 % de prueba y después se dividió el resto en entrenamiento y validación. "
    "La prueba **no se usa para elegir nada**: solo se usará una vez, en la evaluación final (fase 4).",
    "**Revisión de fuga.** Se revisaron las dos variables de pago (matrícula al día y deudor), porque podrían "
    "registrarse después del abandono y anunciar el resultado en vez de predecirlo.",
    "**Capacidad de separar.** Para cada una de las 13 candidatas se calculó, en entrenamiento, qué tan bien separa "
    "por sí sola a quienes abandonan (AUC de una sola variable, expresada entre 0,5 y 1).",
    "**Redundancia.** Se calculó la correlación entre las variables conservadas para descartar duplicados.",
    "**Escalado.** Se ajustó un StandardScaler con entrenamiento y se guardaron su media y desviación, que el sitio "
    "web usará para calcular igual que Python.",
    "**Particiones guardadas.** Los índices de cada partición quedaron en data/processed/particiones.json, con una "
    "huella para comprobar que las fases siguientes usan exactamente las mismas.",
])
parrafo("**Sin variables derivadas:** no se crea la tasa de aprobación (aprobadas ÷ inscritas). El formulario pide "
        "valores directos. La regresión logística da un peso a cada variable por separado, así que no calcula esa "
        "tasa. Pero con inscritas y aprobadas juntas puede expresar que, a igual cantidad de inscritas, más "
        "aprobadas significa menos riesgo.")

subtitulo("2.3 Resultados")
parrafo("**Partición.** Las tres partes conservan la misma proporción de abandono que el archivo completo:")
nombres_part = {"entrenamiento": "Entrenamiento", "validacion": "Validación", "prueba": "Prueba"}
usos_part = {"entrenamiento": "Ajustar el modelo, elegir variables y escalar",
             "validacion": "Comparar modelos y fijar los umbrales u₁ y u₂",
             "prueba": "Evaluación final, una sola vez"}
tabla(["Partición", "Estudiantes", "% del total", "Abandonos", "% abandono", "Para qué se usa"],
      [[nombres_part[k], num(v["filas"]), pct(v["pct_filas"]), num(v["abandonos"]), pct(v["pct_abandono"]), usos_part[k]]
       for k, v in pa.items()] +
      [["Total", num(sum(v["filas"] for v in pa.values())), "100 %", num(sum(v["abandonos"] for v in pa.values())),
        pct(PREP["abandono_global_pct"]), ""]],
      [1.1, 0.9, 0.8, 0.85, 0.85, 2.3], tam=Pt(9.5))

parrafo("**Revisión de fuga** (solo entrenamiento). Ninguna variable supera el 95 % fijado, así que las dos se conservan:")
tabla(["Variable", "Grupo de riesgo", "Estudiantes del grupo", "Abandono en el grupo", "Abandono en el resto", "Decisión"],
      [[f["nombre"], f["grupo_riesgo"], f"{num(f['estudiantes_grupo'])} ({pct(f['pct_grupo'])})", pct(f["abandono_grupo"]),
        pct(f["abandono_resto"]), (f"**{f['decision']}**", VERDE_OK if not f["fuga"] else None)] for f in PREP["fuga"]],
      [1.2, 1.3, 1.1, 0.9, 0.9, 1.0], tam=Pt(9.5))
mat = next(f for f in PREP["fuga"] if f["variable"] == "Tuition fees up to date")
parrafo(f"**Limitación que se declara:** entre quienes no tienen la matrícula al día abandona el {pct(mat['abandono_grupo'])}, "
        f"frente al {pct(mat['abandono_resto'])} del resto. Es una señal fuerte, pero queda por debajo del límite fijado "
        "y se conserva según la regla. La ficha de UCI no indica en qué fecha se registró el estado de pago. Por eso "
        "parte de esa señal podría ser consecuencia del abandono y no una causa. Se tendrá en cuenta al interpretar "
        "el modelo y en las limitaciones del proyecto.", tam=Pt(10))

parrafo("**Selección de variables.** La capacidad de separar va de 0,5 (no distingue nada) a 1 (separa perfectamente):")
figura(FIG_SELECCION, "Figura 2. Capacidad de separar de cada candidata, calculada solo en entrenamiento.")
filas_sel = []
for c in sorted(PREP["candidatas"], key=lambda c: -c["separacion"]):
    binaria = dic_por_var[c["variable"]]["valores_distintos"] == 2
    sube = "más" in c["sentido"].split("→")[1]
    sentido = ("Sí → " if binaria else "Más alto → ") + ("más abandono" if sube else "menos abandono")
    ok = c["decision"] == "Seleccionada"
    filas_sel.append([c["nombre"], dec(c["separacion"]), sentido,
                      (f"**{c['decision']}**", VERDE_OK if ok else TEXTO_SEC), c["motivo"]])
tabla(["Variable", "Separa", "Relación con el abandono", "Decisión", "Motivo"], filas_sel,
      [1.9, 0.6, 1.5, 1.0, 1.9], tam=Pt(9))
pares = PREP["pares_correlacion_alta"]
parrafo(f"No hubo variables redundantes: ningún par superó |r| = 0,80." if not pares else
        f"Pares con correlación alta: {len(pares)}.", tam=Pt(10))

parrafo(f"**Variables finales ({len(sel)}).** Son exactamente los campos del formulario del sitio web. Valores de "
        "entrenamiento con los que se escalan:")
filas_fin = []
for v in fin:
    tipo = "Sí / No" if v["binaria"] else "Número"
    rango = "0 o 1" if v["binaria"] else f"{v['min_ent']:g} a {v['max_ent']:g}"
    filas_fin.append([v["nombre"], tipo, rango, dec(v["media_ent"], 2), dec(v["desv_ent"], 2)])
tabla(["Campo del formulario", "Tipo", "Rango en entrenamiento", "Media", "Desviación"], filas_fin,
      [2.3, 0.9, 1.4, 0.8, 0.9], tam=Pt(9.5), primera_col_negrita=True)

subtitulo("2.4 Pruebas realizadas")
ok2 = sum(p["ok"] for p in PREP["pruebas"])
parrafo(f"El script scripts/fase2_preparacion.py ejecuta {len(PREP['pruebas'])} pruebas automáticas. "
        f"Resultado: **{ok2} de {len(PREP['pruebas'])} superadas.**")
tabla(["N.º", "Prueba", "Resultado obtenido", "Estado"],
      [[str(i), p["prueba"], p["detalle"],
        ("**Superada**", VERDE_OK) if p["ok"] else ("**Fallida**", RGBColor(0xC0, 0x1C, 0x1C))]
       for i, p in enumerate(PREP["pruebas"], 1)],
      [0.4, 3.0, 1.9, 0.9], tam=Pt(9))

subtitulo("2.5 Control de calidad de la fase 2")
control_calidad(f"Se verificó que las tres particiones no comparten estudiantes y conservan la misma proporción de "
                f"abandono ({pct(PREP['abandono_global_pct'])}). También que el modelo solo recibirá datos disponibles al "
                "cierre del 1.er semestre (ni el objetivo, ni variables del 2.º semestre, ni atributos sensibles). Por "
                "último, que la revisión de fuga, la selección de variables y el escalado se calcularon solo con "
                "entrenamiento, siguiendo reglas fijadas antes de calcular.")

# ---------------------------------------------------------------------------
# FASE 3
# ---------------------------------------------------------------------------
def tabla_pruebas(lista):
    tabla(["N.º", "Prueba", "Resultado obtenido", "Estado"],
          [[str(i), p["prueba"], p.get("detalle", ""),
            ("**Superada**", VERDE_OK) if p["ok"] else ("**Fallida**", RGBColor(0xC0, 0x1C, 0x1C))]
           for i, p in enumerate(lista, 1)],
          [0.4, 3.0, 1.9, 0.9], tam=Pt(9))


vm, vb = MODL["validacion"]["modelo"], MODL["validacion"]["referencia"]
titulo_seccion("Fase 3. Modelado")

subtitulo("3.1 Reglas fijadas antes de entrenar")
parrafo("Se escribieron el 09/12/2026 a las 01:56 (archivo docs/REGLAS_FASE3.md), antes de entrenar ningún modelo. "
        "Se ajusta con entrenamiento y se elige con validación. **La prueba no se usa en esta fase.**")
tabla(["Regla", "Qué se fijó"], [
    ["Modelo", "Regresión logística con las 7 variables escaladas, sin pesos por clase, solver lbfgs, max_iter 1000, "
               "random_state 42"],
    ["Regularización C", "Se prueban 0,001; 0,01; 0,1; 1; 10 y 100. Gana la de menor pérdida logarítmica (log-loss) en "
                         "validación; si empatan (diferencia < 0,001), la más simple (C más pequeña)"],
    ["Umbral u₁", "Entre 0,01 y 0,99, el de mayor F1 de los que logran recall ≥ 0,80 en validación"],
    ["Umbral u₂", "0,50: a partir de ahí abandonar es más probable que seguir"],
    ["Plan B", "Árbol de decisión pequeño, solo si ningún umbral logra recall 0,80 o si la regresión no supera a la "
               "regla simple en F1 (en validación)"],
], [1.2, 4.0], primera_col_negrita=True)

subtitulo("3.2 Algoritmo y justificación")
vinetas([
    "**Da una probabilidad**, que es lo que necesita la recomendación en tres niveles.",
    "**Es interpretable:** cada variable tiene un peso con signo que se puede explicar (más materias aprobadas, menos riesgo).",
    "**Es liviano:** el modelo completo son 22 números (7 pesos, el intercepto y la media y desviación de cada variable). "
    "El navegador lo calcula sin servidor.",
    "**El desbalance se maneja con el umbral**, elegido en validación, y no con pesos por clase. Así la probabilidad "
    "que muestra el sitio es una probabilidad real.",
])

subtitulo("3.3 Procedimiento")
numerada([
    "**Regla de referencia.** Se aplicó en validación la regla simple del criterio (aprobó menos de la mitad de las "
    "inscritas, o ninguna inscrita).",
    "**Elección de C.** Se entrenó un modelo por cada valor de C y se midió su pérdida logarítmica en validación.",
    "**Umbral u₁.** Con el modelo elegido se calcularon recall y F1 de validación para cada umbral de 0,01 a 0,99.",
    "**Revisión del plan B.** Se comprobó en validación que la regresión logística supera a la regla simple.",
    "**Congelamiento.** El 09/12/2026 a las 02:04, antes de usar la prueba, se dejaron por escrito C, u₁ y la regla de "
    "los casos precargados. Desde ahí no se cambió nada.",
])

subtitulo("3.4 Resultados")
parrafo(f"**Elección de C.** C = 1, 10 y 100 empatan dentro de 0,001; según la regla se elige la más simple: "
        f"**C = {MODL['C_elegida']}**.")
tabla(["C", "Log-loss en validación", "AUC en validación"],
      [[dec(g["C"], 3).rstrip("0").rstrip(","), dec(g["logloss_val"], 4), dec(g["auc_val"], 3)] for g in MODL["grilla_C"]],
      [1.0, 1.6, 1.6], tam=Pt(9.5))
parrafo("**Pesos del modelo** (variables escaladas: el peso indica cuánto cambia el riesgo por cada desviación "
        "estándar). Positivo sube el riesgo y negativo lo baja:")
tabla(["Variable", "Peso", "Efecto"],
      [[c["nombre"], dec(c["coef_escalado"], 3), "Sube el riesgo" if c["coef_escalado"] > 0 else "Baja el riesgo"]
       for c in MODL["coeficientes"]] + [["Intercepto", dec(MODL["intercepto"], 3), ""]],
      [2.6, 1.0, 1.6], tam=Pt(9.5), primera_col_negrita=True)
parrafo("Materias inscritas tiene peso positivo porque se lee junto con aprobadas: con las mismas aprobadas, más "
        "inscritas significa más materias sin aprobar.", tam=Pt(10))
parrafo(f"**Comparación en validación**, con el umbral **u₁ = {dec(MODL['u1'], 2)}**:")
tabla(["Métrica (validación)", "Regla simple", "Regresión logística"], [
    ["Recall", dec(vb["recall"]), dec(vm["recall"])],
    ["Precisión", dec(vb["precision"]), dec(vm["precision"])],
    ["F1", dec(vb["f1"]), dec(vm["f1"])],
    ["AUC", "—", dec(vm["auc"])],
], [2.0, 1.5, 1.5], tam=Pt(9.5), primera_col_negrita=True)
parrafo("La regresión logística supera a la regla simple en F1, así que **no se necesitó el plan B**.")
figura(FIG_UMBRAL, f"Figura 3. Recall y F1 en validación según el umbral. u₁ = {dec(MODL['u1'], 2)} y u₂ = 0,50.")
tabla(["Nivel (validación)", "Estudiantes", "Abandono real"],
      [[n["nivel"], f"{n['estudiantes']} ({pct(n['pct'])})", pct(n["abandono_real_pct"])] for n in MODL["niveles_validacion"]],
      [2.4, 1.4, 1.4], tam=Pt(9.5))

subtitulo("3.5 Pruebas realizadas")
parrafo(f"El script scripts/fase3_modelado.py ejecuta {len(MODL['pruebas'])} pruebas. Resultado: "
        f"**{sum(p['ok'] for p in MODL['pruebas'])} de {len(MODL['pruebas'])} superadas.**")
tabla_pruebas(MODL["pruebas"])

subtitulo("3.6 Control de calidad de la fase 3")
control_calidad("Se fijó la semilla (random_state = 42) en la partición y en el entrenamiento: entrenar dos veces da "
                "exactamente los mismos coeficientes. C y los umbrales se eligieron con validación, sin usar la prueba, "
                "siguiendo reglas escritas antes de entrenar.")

# ---------------------------------------------------------------------------
# FASE 4
# ---------------------------------------------------------------------------
em, eb, ec = EVAL["modelo"], EVAL["referencia"], EVAL["criterio"]
titulo_seccion("Fase 4. Evaluación")

subtitulo("4.1 Procedimiento")
parrafo(f"Se evaluó **una sola vez** con los {EVAL['estudiantes_prueba']} estudiantes de prueba, que el modelo nunca vio, "
        "con el modelo y los umbrales congelados el 09/12/2026 a las 02:04. Después de ver el resultado no se cambió nada "
        "(script scripts/fase4_evaluacion.py).")

subtitulo("4.2 Resultados")
parrafo(f"**Métrica principal: recall de Abandono = {dec(em['recall'])}.** El modelo detecta a {em['vp']} de los "
        f"{em['vp'] + em['fn']} estudiantes que abandonaron.")
tabla(["Condición del criterio", "Valor obtenido", "Exigido", "¿Cumple?"], [
    ["Recall de Abandono en prueba", dec(ec["recall_modelo"]), "≥ 0,750",
     ("**Sí**", VERDE_OK) if ec["cumple_recall"] else ("**No**", RGBColor(0xC0, 0x1C, 0x1C))],
    ["F1 del modelo frente a la regla simple", dec(ec["f1_modelo"]), f"> {dec(ec['f1_referencia'])}",
     ("**Sí**", VERDE_OK) if ec["cumple_f1"] else ("**No**", RGBColor(0xC0, 0x1C, 0x1C))],
], [2.4, 1.1, 1.0, 0.8], tam=Pt(9.5), primera_col_negrita=True)
parrafo("**Se cumple el criterio de éxito.**" if ec["cumple"] else "**No se cumple el criterio de éxito.**")
parrafo(f"**Matriz de confusión** con el corte u₁ = {dec(EVAL['u1'], 2)} (\"lo envía a intervención\" = tutoría preventiva "
        "o intervención prioritaria):")
tabla(["Real \\ Predicción", "Lo envía a intervención", "No lo envía"], [
    ["Abandonó", f"{em['vp']} (detectados a tiempo)", (f"**{em['fn']} (no detectados)**", RGBColor(0xC0, 0x1C, 0x1C))],
    ["No abandonó", f"{em['fp']} (apoyo de más)", f"{em['vn']} (sin intervención, bien)"],
], [1.6, 2.0, 2.0], tam=Pt(10), primera_col_negrita=True)
tabla(["Métrica (prueba)", "Regla simple", "Rumbo"], [
    ["Recall (principal)", dec(eb["recall"]), dec(em["recall"])],
    ["Precisión", dec(eb["precision"]), dec(em["precision"])],
    ["F1", dec(eb["f1"]), dec(em["f1"])],
    ["Exactitud", dec(eb["exactitud"]), dec(em["exactitud"])],
    ["AUC ROC", "—", dec(em["auc"])],
    ["Abandonos no detectados", str(eb["fn"]), str(em["fn"])],
    ["Enviados a intervención", pct(eb["marcados_pct"]), pct(em["marcados_pct"])],
], [2.2, 1.4, 1.4], tam=Pt(9.5), primera_col_negrita=True)
figura(FIG_NIVELES, "Figura 4. Abandono real en cada nivel de recomendación (conjunto de prueba).")
cal_med = next(t for t in EVAL["calibracion"] if t["desde"] == 0.3)
parrafo("**Calibración:** en la mayoría de los tramos la probabilidad promedio del modelo se parece al abandono real. "
        f"La excepción es el tramo de 0,3 a 0,5 ({cal_med['estudiantes']} estudiantes): el modelo da en promedio "
        f"{pct(cal_med['prob_media_pct'])} y abandonó el {pct(cal_med['abandono_real_pct'])}, es decir, ahí **subestima** "
        "el riesgo. Es el tramo de la tutoría preventiva, que de todos modos recibe intervención:")
tabla(["Tramo de probabilidad", "Estudiantes", "Probabilidad media", "Abandono real"],
      [[f"{dec(t['desde'], 1)} a {dec(t['hasta'], 1)}", str(t["estudiantes"]), pct(t["prob_media_pct"]),
        pct(t["abandono_real_pct"])] for t in EVAL["calibracion"]],
      [1.6, 1.1, 1.4, 1.3], tam=Pt(9.5))

subtitulo("4.3 Pruebas realizadas")
parrafo(f"Resultado: **{sum(p['ok'] for p in EVAL['pruebas'])} de {len(EVAL['pruebas'])} superadas.**")
tabla_pruebas(EVAL["pruebas"])

subtitulo("4.4 Control de calidad de la fase 4")
control_calidad(f"Se evaluó con datos no usados en el entrenamiento (partición de prueba, {EVAL['estudiantes_prueba']} "
                "estudiantes), una sola vez y con el modelo congelado antes. La matriz de confusión suma todos los "
                "estudiantes de prueba, y el recall y la precisión calculados a mano coinciden con scikit-learn.")

# ---------------------------------------------------------------------------
# FASE 5
# ---------------------------------------------------------------------------
titulo_seccion("Fase 5. Despliegue")

subtitulo("5.1 Cómo se integra el modelo en el sitio")
vinetas([
    "**Sin servidor.** El sitio es HTML, CSS y JavaScript estático. El navegador aplica la misma fórmula de la "
    "regresión logística: p = 1 / (1 + e^−z), con z = intercepto + Σ peso · (valor − media) / desviación.",
    "**assets/model.json** guarda los pesos, el intercepto, la media y desviación de cada variable, los umbrales y la "
    f"definición del formulario (huella {MODJ['huella']}). Lo genera scripts/fase5_exportar.py desde el modelo entrenado.",
    "**assets/report.json** guarda todos los resultados que muestra el sitio (métricas, tablas, casos y paridad). "
    "Las reglas fijadas de antemano (por ejemplo 0,75 o 70/15/15) están escritas como texto.",
    "**predict.js** hace el cálculo. Lo usan tanto el sitio como la prueba de paridad (verify.mjs).",
])

subtitulo("5.2 Sección «Probar el modelo»")
vinetas([
    "**Ingreso de un caso:** formulario con las 7 variables del modelo, agrupadas en rendimiento del 1.er semestre, "
    "situación económica e ingreso a la carrera.",
    "**Respuesta del modelo:** probabilidad de abandono, un medidor con los umbrales u₁ y u₂, el nivel de riesgo y las "
    "tres variables que más pesaron en ese resultado.",
    "**Recomendación concreta** según el nivel y los datos del propio caso (tabla siguiente).",
    "**Casos de prueba:** 3 estudiantes reales precargados, uno por nivel, cada uno con una explicación.",
])
tabla(["Nivel", "Probabilidad", "Acción recomendada"], [
    ["Seguimiento regular (riesgo bajo)", f"menor que {dec(MODJ['umbrales']['u1'], 2)}",
     "Sin intervención especial; informar sobre tutoría y bienestar. Si tiene deudas o la matrícula no está al día: "
     "informar sobre opciones de pago y becas"],
    ["Tutoría preventiva (riesgo medio)", f"{dec(MODJ['umbrales']['u1'], 2)} a {dec(MODJ['umbrales']['u2'], 2)}",
     "Reunión con un tutor en las próximas 2 semanas y plan de estudio del 2.º semestre; revisar las materias no "
     "aprobadas; si hay problema de pago, derivar a becas y ayuda económica"],
    ["Intervención prioritaria (riesgo alto)", f"{dec(MODJ['umbrales']['u2'], 2)} o más",
     "Tutor personal esta semana y derivación a bienestar estudiantil; si no aprobó o no inscribió materias, revisar "
     "la carga del 2.º semestre o contactarlo; si hay problema de pago, derivar a becas y ayuda económica"],
], [1.7, 0.9, 3.4], tam=Pt(9.5), primera_col_negrita=True)
parrafo("**Validaciones del formulario:** no se calcula si faltan datos, si un valor sale de su escala (por ejemplo, "
        "un promedio mayor que 20) o si hay más aprobadas que inscritas. Si aprobó 0 materias, el promedio se fija en 0, "
        "como en los datos. Se avisa (sin bloquear) cuando un valor está fuera de lo visto en entrenamiento.", tam=Pt(10))

subtitulo("5.3 Casos precargados")
parrafo("Regla fijada antes de ver la prueba: en cada nivel, el estudiante de prueba con la probabilidad más cercana a "
        "la mediana del nivel, **sin mirar si el modelo acertó**. Los tres abandonaron en la realidad. El de riesgo "
        "bajo es un error del modelo (falso negativo) y el sitio lo explica.")
nombres_nivel = {n["id"]: n["nombre"] for n in MODJ["niveles"]}
cas_par = {c["nivel"]: c for c in PARI["casos"]}
tabla(["Caso", "Datos", "Python", "Sitio", "Nivel", "Qué pasó"],
      [[f"Estudiante {i} (fila {c['fila']})", c["resumen"], pct(100 * c["prob_python"]),
        pct(100 * cas_par[c["nivel"]]["sitio"]), nombres_nivel[c["nivel"]], c["situacion_real"]]
       for i, c in enumerate(REPO["casos"], 1)],
      [1.1, 2.4, 0.7, 0.7, 1.1, 1.0], tam=Pt(9))

subtitulo("5.4 Pruebas realizadas")
parrafo(f"**Paridad Python y JavaScript** (node verify.mjs, Node {PARI['node']}): "
        f"**{sum(p['ok'] for p in PARI['pruebas'])} de {len(PARI['pruebas'])} superadas.**")
tabla_pruebas(PARI["pruebas"])
parrafo("**Pruebas en el navegador** (sitio servido en local):")
vinetas([
    "Los 3 casos precargados se cargan en el formulario y dan la misma probabilidad y el mismo nivel que en Python.",
    "Con más aprobadas que inscritas, o con un promedio fuera de 0 a 20, el sitio muestra el error y no calcula.",
    "Todas las cifras del sitio se completan desde report.json; ninguna queda vacía. Sin errores en la consola.",
    "En pantalla de celular (375 px) no hay desplazamiento horizontal y el menú se desliza.",
])

subtitulo("5.5 Control de calidad de la fase 5")
control_calidad(f"Los casos de prueba dan en el sitio el mismo resultado que en el entorno de entrenamiento: en las "
                f"{PARI['filas']} filas de prueba la diferencia máxima de probabilidad es {PARI['diferencia_maxima']:.1e} "
                f"y el nivel coincide en {PARI['niveles_iguales']} de {PARI['filas']}.".replace(".", ",", 1)
                .replace("e-16", "·10⁻¹⁶").replace("e-15", "·10⁻¹⁵").replace("e-", "·10^-"))

# ---------------------------------------------------------------------------
# FASE 6
# ---------------------------------------------------------------------------
marc = EVAL["modelo"]["marcados_pct"]
titulo_seccion("Fase 6. Monitoreo y mantenimiento")

subtitulo("6.1 Qué podría cambiar en los datos")
vinetas([
    "**Otra universidad u otro país.** Los datos son de Portugal. Para usarlo en una universidad boliviana hay que "
    "reentrenarlo con datos locales y volver a evaluarlo.",
    "**Cambios académicos:** nuevos planes de estudio, modalidad virtual o cambios en la forma de calificar.",
    "**Cambios económicos:** nuevas becas, aranceles o una crisis, que mueven matrícula al día, deudor y becado.",
])

subtitulo("6.2 Indicadores y umbrales")
tabla(["Indicador", "Cada cuánto", "Acción"], [
    ["**Recall con la nueva cohorte**", "Cuando se conoce quién abandonó", "**Si es menor que 0,75: reentrenar**"],
    ["% de estudiantes enviados a intervención", "Cada semestre",
     f"Si sale de {pct(marc - 10)} a {pct(marc + 10)} (±10 puntos del {pct(marc)} de prueba): revisar datos y modelo"],
    ["% de casos fuera de los rangos de entrenamiento", "Cada semestre", "Si supera el 5 %: revisar"],
    ["Diferencia de recall entre mujeres y hombres", "Cada año", "Si supera 10 puntos: revisar equidad"],
], [2.2, 1.4, 2.6], tam=Pt(9.5))
parrafo("El recall real solo se conoce cuando termina la duración normal de la carrera. Por eso se agrega un "
        "indicador que se puede medir cada semestre (el porcentaje enviado a intervención) como alerta temprana.",
        tam=Pt(10))

subtitulo("6.3 Revisión de equidad")
parrafo("El modelo no usa el género. Se usó solo para revisar, en prueba, si se equivoca más con un grupo:")
tabla(["Grupo", "Estudiantes", "Abandono real", "Recall", "Precisión", "Enviados"],
      [[g["grupo"], str(g["estudiantes"]), pct(g["abandono_real_pct"]), dec(g["recall"]), dec(g["precision"]),
        pct(g["marcados_pct"])] for g in EVAL["equidad_genero"]],
      [1.1, 1.0, 1.1, 0.9, 0.9, 0.9], tam=Pt(9.5), primera_col_negrita=True)
eq = {g["grupo"]: g for g in EVAL["equidad_genero"]}
parrafo(f"El recall es parecido en los dos grupos ({dec(eq['Mujeres']['recall'])} y {dec(eq['Hombres']['recall'])}). "
        "Se envía a más hombres a intervención porque en estos datos abandonan más "
        f"({pct(eq['Hombres']['abandono_real_pct'])} frente a {pct(eq['Mujeres']['abandono_real_pct'])}).", tam=Pt(10))

subtitulo("6.4 Riesgo ético y mitigación")
parrafo("**Riesgo:** usar la probabilidad para etiquetar, sancionar o negar becas o admisión, en vez de para apoyar, y "
        "el efecto de profecía autocumplida si el estudiante o los docentes conocen la etiqueta.")
parrafo("**Mitigación:** el modelo solo prioriza apoyo; siempre decide una persona (tutor o bienestar estudiantil); no "
        "usa atributos sensibles; y el resultado no se comunica al estudiante como una etiqueta.")

subtitulo("6.5 Limitaciones")
vinetas([
    "La ficha no indica cuándo se registró el estado de pago. Parte de la señal de «matrícula al día» podría ser "
    "consecuencia del abandono (fase 2).",
    f"Con u₁ = {dec(EVAL['u1'], 2)} se envía a intervención al {pct(marc)} de los estudiantes. La universidad debe "
    "tener capacidad de tutoría para ese volumen.",
    "Los datos son de una sola institución de Portugal y de cohortes pasadas.",
])

subtitulo("6.6 Control de calidad de la fase 6")
control_calidad("Se definió el indicador a vigilar y el valor a partir del cual se reentrena: si el recall medido con "
                f"una nueva cohorte baja de 0,75, se reentrena. Como alerta temprana, si el porcentaje enviado a "
                f"intervención se aleja más de 10 puntos del {pct(marc)} de la prueba, se revisan los datos y el modelo.")


# Idioma español en el texto agregado (corrector ortográfico de Word).
# Solo los párrafos nuevos: el texto del docente queda como estaba.
for p in doc.paragraphs[INICIO_AGREGADO:]:
    for r in p.runs:
        rPr = r._element.get_or_add_rPr()
        if rPr.find(qn("w:lang")) is None:
            lang = OxmlElement("w:lang")
            lang.set(qn("w:val"), "es-BO")
            rPr.append(lang)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("Informe generado:", OUT)
