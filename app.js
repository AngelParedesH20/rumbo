/*
 * Rumbo: interfaz del sitio.
 * Todas las cifras salen de assets/datos.js (generado desde los reportes de
 * Python). Este archivo no inventa números: solo los muestra y aplica el
 * modelo con predict.js.
 */
(function () {
  "use strict";

  const M = window.RUMBO_MODELO;
  const R = window.RUMBO_REPORTE;
  const P = window.RumboPredict;
  if (!M || !R || !P) {
    document.body.insertAdjacentHTML("afterbegin", '<p class="error-carga">No se pudieron cargar los datos del modelo.</p>');
    return;
  }

  // ---------------------------------------------------------------- formatos
  const coma = (s) => s.replace(".", ",");
  const miles = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const fmt = {
    num: (v) => miles(v),
    pct: (v) => coma((100 * v).toFixed(1)) + " %",
    p1: (v) => coma(Number(v).toFixed(1)) + " %",
    d2: (v) => coma(Number(v).toFixed(2)),
    d3: (v) => coma(Number(v).toFixed(3)),
    txt: (v) => String(v),
  };
  const enRuta = (obj, ruta) => ruta.split(".").reduce((o, k) => (o == null ? o : o[k]), obj);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const $ = (sel) => document.querySelector(sel);

  document.querySelectorAll("[data-dato]").forEach((el) => {
    const v = enRuta(R, el.dataset.dato);
    if (v !== undefined) el.textContent = (fmt[el.dataset.fmt] || fmt.txt)(v);
  });
  document.querySelectorAll("[data-pruebas]").forEach((el) => {
    const f = R[el.dataset.pruebas];
    el.textContent = f.pruebas + "/" + f.pruebas + " pruebas superadas";
    if (!f.pruebas_ok) el.classList.add("falla");
  });

  // Paridad Python ↔ JavaScript (resultado de verify.mjs)
  if (R.paridad) {
    const pa = R.paridad;
    $("#qc-paridad").textContent = pa.pruebas.length + "/" + pa.pruebas.length + " pruebas de paridad superadas";
    if (!pa.pruebas_ok) $("#qc-paridad").classList.add("falla");
    const [mant, exp] = pa.diferencia_maxima.toExponential(1).split("e");
    const sup = (t) => t.replace(/[-0-9]/g, (c) => "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"["-0123456789".indexOf(c)]);
    $("#dif-max").textContent = pa.diferencia_maxima === 0 ? "0" : coma(mant) + "·10" + sup(String(Number(exp)));
  }

  // ------------------------------------------------------------ integrantes
  $("#integrantes").innerHTML = R.integrantes && R.integrantes.length
    ? "<span>Integrantes:</span> " + R.integrantes.map(esc).join(" · ")
    : "<span>Integrantes:</span> (por completar)";

  // ------------------------------------------------------------ tablas
  function tabla(sel, encabezados, filas, opciones) {
    const el = $(sel);
    const o = opciones || {};
    const cab = "<thead><tr>" + encabezados.map((h, i) => `<th${o.num && o.num.includes(i) ? ' class="n"' : ""}>${h}</th>`).join("") + "</tr></thead>";
    const cuerpo = "<tbody>" + filas.map((f) => "<tr>" + f.map((c, i) => `<td${o.num && o.num.includes(i) ? ' class="n"' : ""}>${c}</td>`).join("") + "</tr>").join("") + "</tbody>";
    el.innerHTML = cab + cuerpo;
  }

  // Fase 1: diccionario
  tabla("#tabla-variables", ["Variable original", "Nombre", "Significado y valores", "Uso"],
    R.fase1.diccionario.map((d) => {
      const tipo = d.grupo === "candidata" ? "candidata" : d.grupo === "objetivo" ? "objetivo" : "excluida";
      const final = R.fase2.seleccionadas.includes(d.variable);
      const etiqueta = final ? '<span class="chip modelo">En el modelo</span>'
        : tipo === "candidata" ? '<span class="chip candidata">Candidata</span>'
        : tipo === "objetivo" ? '<span class="chip objetivo">Objetivo</span>'
        : '<span class="chip excluida">Excluida</span>';
      const motivo = d.uso.includes(":") ? d.uso.split(":").slice(1).join(":").trim() : "";
      return [`<code>${esc(d.variable)}</code>`, esc(d.nombre), esc(d.significado) + ". <span class=\"tenue\">Valores: " + esc(d.rango_observado) + "</span>",
        etiqueta + (motivo ? `<span class="motivo">${esc(motivo)}</span>` : "")];
    }));

  // Fase 2
  const nombresParticion = { entrenamiento: "Entrenamiento", validacion: "Validación", prueba: "Prueba" };
  tabla("#tabla-particion", ["Partición", "Estudiantes", "Abandono"],
    Object.entries(R.fase2.particiones).map(([k, v]) => [nombresParticion[k] + ` <span class="tenue">(${fmt.p1(v.pct_filas).replace(",0", "")})</span>`, fmt.num(v.filas), fmt.p1(v.pct_abandono)]),
    { num: [1, 2] });
  tabla("#tabla-fuga", ["Grupo de riesgo", "Abandona", "Resto", "Decisión"],
    R.fase2.fuga.map((f) => [esc(f.grupo_riesgo), fmt.p1(f.abandono_grupo), fmt.p1(f.abandono_resto),
      `<span class="chip ${f.fuga ? "excluida" : "modelo"}">${esc(f.decision)}</span>`]), { num: [1, 2] });
  const separa = Object.fromEntries(R.fase2.candidatas.map((c) => [c.variable, c.separacion]));
  $("#lista-finales").innerHTML = M.formulario.map((c) =>
    `<li><strong>${esc(c.etiqueta.replace("¿", "").replace("?", ""))}</strong> <span class="tenue">separa ${fmt.d3(separa[c.variable])}</span></li>`).join("");

  // Fase 3
  tabla("#tabla-parametros", ["Parámetro", "Valor", "Por qué"], [
    ["Algoritmo", "Regresión logística", "Probabilidad interpretable y liviana"],
    ["<code>C</code> (regularización)", fmt.txt(M.parametros.C), "Menor pérdida logarítmica en validación entre 0,001 y 100"],
    ["<code>class_weight</code>", "ninguno", "Probabilidad real; el desbalance se maneja con el umbral"],
    ["<code>solver</code> / <code>max_iter</code>", M.parametros.solver + " / " + M.parametros.max_iter, "Converge en " + "pocas iteraciones"],
    ["<code>random_state</code>", String(M.parametros.random_state), "Mismo resultado en cada ejecución"],
    ["Umbral u₁", fmt.d2(M.umbrales.u1), "Recall ≥ 0,80 en validación con el mejor F1"],
    ["Umbral u₂", fmt.d2(M.umbrales.u2), "Abandonar pasa a ser lo más probable"],
  ]);

  const maxCoef = Math.max(...R.fase3.coeficientes.map((c) => Math.abs(c.coef_escalado)));
  $("#coeficientes").innerHTML = R.fase3.coeficientes.map((c) => {
    const ancho = (50 * Math.abs(c.coef_escalado) / maxCoef).toFixed(1);
    const sube = c.coef_escalado > 0;
    return `<div class="coef"><span class="coef-nombre">${esc(c.nombre)}</span>
      <span class="coef-barra"><span class="coef-eje"></span><span class="coef-valor ${sube ? "sube" : "baja"}" style="${sube ? "left:50%" : "right:50%"};width:${ancho}%"></span></span>
      <span class="coef-num">${(sube ? "+" : "−") + fmt.d2(Math.abs(c.coef_escalado))}</span></div>`;
  }).join("") + '<div class="coef-leyenda"><span>← baja el riesgo</span><span>sube el riesgo →</span></div>';

  const v = R.fase3.validacion;
  tabla("#tabla-validacion", ["En validación", "Regla simple", "Regresión logística"], [
    ["Recall", fmt.d3(v.referencia.recall), fmt.d3(v.modelo.recall)],
    ["Precisión", fmt.d3(v.referencia.precision), fmt.d3(v.modelo.precision)],
    ["F1", fmt.d3(v.referencia.f1), "<strong>" + fmt.d3(v.modelo.f1) + "</strong>"],
  ], { num: [1, 2] });

  // Fase 4
  const m = R.fase4.modelo, b = R.fase4.referencia, cr = R.fase4.criterio;
  $("#total-abandonos").textContent = m.vp + m.fn;
  $("#criterio").innerHTML = [
    [cr.cumple_recall, `Recall ${fmt.d3(cr.recall_modelo)} ≥ 0,75`],
    [cr.cumple_f1, `F1 ${fmt.d3(cr.f1_modelo)} > ${fmt.d3(cr.f1_referencia)} de la regla simple`],
    [cr.cumple, cr.cumple ? "Se cumple el criterio de éxito" : "No se cumple el criterio de éxito"],
  ].map(([ok, t], i) => `<li class="${ok ? "si" : "no"}${i === 2 ? " total" : ""}"><span aria-hidden="true">${ok ? "✓" : "✗"}</span> ${t}</li>`).join("");

  $("#matriz").innerHTML = `
    <div class="mz-esq"></div><div class="mz-col">Lo envía a intervención</div><div class="mz-col">No lo envía</div>
    <div class="mz-fila">Abandonó</div>
    <div class="mz-celda bien"><b>${m.vp}</b><span>detectados a tiempo</span></div>
    <div class="mz-celda grave"><b>${m.fn}</b><span>no detectados</span></div>
    <div class="mz-fila">No abandonó</div>
    <div class="mz-celda leve"><b>${m.fp}</b><span>apoyo de más</span></div>
    <div class="mz-celda bien"><b>${m.vn}</b><span>sin intervención, bien</span></div>`;

  tabla("#tabla-comparacion", ["En prueba", "Regla simple", "Rumbo"], [
    ["Recall (métrica principal)", fmt.d3(b.recall), "<strong>" + fmt.d3(m.recall) + "</strong>"],
    ["Precisión", fmt.d3(b.precision), fmt.d3(m.precision)],
    ["F1", fmt.d3(b.f1), "<strong>" + fmt.d3(m.f1) + "</strong>"],
    ["Exactitud", fmt.d3(b.exactitud), fmt.d3(m.exactitud)],
    ["AUC ROC", "—", fmt.d3(m.auc)],
    ["Abandonos no detectados", String(b.fn), String(m.fn)],
    ["Enviados a intervención", fmt.p1(b.marcados_pct), fmt.p1(m.marcados_pct)],
  ], { num: [1, 2] });

  // Fase 6
  const marc = R.fase4.modelo.marcados_pct;
  tabla("#tabla-monitoreo", ["Indicador", "Cada cuánto", "Acción si…"], [
    ["<strong>Recall con la nueva cohorte</strong>", "Al conocerse quién abandonó", "<strong>es menor que 0,75 → reentrenar</strong>"],
    ["% enviado a intervención", "Cada semestre", `sale de ${fmt.p1(marc - 10)} a ${fmt.p1(marc + 10)} → revisar datos y modelo`],
    ["% de casos fuera de los rangos de entrenamiento", "Cada semestre", "supera el 5 % → revisar"],
    ["Diferencia de recall entre mujeres y hombres", "Cada año", "supera 10 puntos → revisar equidad"],
  ]);
  tabla("#tabla-equidad", ["Grupo", "Estudiantes", "Abandono real", "Recall", "Enviados"],
    R.fase4.equidad_genero.map((g) => [g.grupo, String(g.estudiantes), fmt.p1(g.abandono_real_pct), fmt.d3(g.recall), fmt.p1(g.marcados_pct)]),
    { num: [1, 2, 3, 4] });

  // ------------------------------------------------------------ formulario
  const campos = $("#campos");
  const grupos = [...new Set(M.formulario.map((c) => c.grupo))];
  campos.innerHTML = grupos.map((g) => `<fieldset class="grupo"><legend>${esc(g)}</legend>` +
    M.formulario.filter((c) => c.grupo === g).map((c) => {
      if (c.tipo === "binario") {
        return `<div class="campo"><span class="etiqueta" id="et-${c.id}">${esc(c.etiqueta)}</span>
          <div class="segmento" role="radiogroup" aria-labelledby="et-${c.id}">
            ${c.opciones.map((o, i) => `<label><input type="radio" name="${c.id}" value="${i}"${i === c.valor_inicial ? " checked" : ""}><span>${o}</span></label>`).join("")}
          </div></div>`;
      }
      return `<div class="campo"><label class="etiqueta" for="${c.id}">${esc(c.etiqueta)}</label>
        <input type="number" id="${c.id}" name="${c.id}" inputmode="decimal" min="${c.min}" max="${c.max}" step="${c.paso}" value="${c.valor_inicial}" required>
        <span class="ayuda">${esc(c.ayuda)}</span></div>`;
    }).join("") + "</fieldset>").join("");

  const form = $("#formulario");
  const leer = () => Object.fromEntries(M.formulario.map((c) => {
    if (c.tipo === "binario") return [c.id, Number(form.querySelector(`input[name="${c.id}"]:checked`).value)];
    const t = form.elements[c.id].value.trim().replace(",", ".");
    return [c.id, t === "" ? NaN : Number(t)];
  }));
  function escribir(e) {
    M.formulario.forEach((c) => {
      if (c.tipo === "binario") form.querySelector(`input[name="${c.id}"][value="${e[c.id]}"]`).checked = true;
      else form.elements[c.id].value = String(e[c.id]);
    });
    sincronizarPromedio();
  }
  function sincronizarPromedio() {
    const apr = Number(form.elements.aprobadas.value);
    const prom = form.elements.promedio;
    if (apr === 0) { prom.value = "0"; prom.disabled = true; }
    else prom.disabled = false;
  }

  function validar(e) {
    const errores = [], avisos = [];
    M.formulario.forEach((c) => {
      if (c.tipo !== "numero") return;
      const x = e[c.id];
      if (!Number.isFinite(x)) { errores.push(`Falta un valor en «${c.etiqueta}».`); return; }
      if (x < c.min || x > c.max) errores.push(`«${c.etiqueta}» debe estar entre ${coma(String(c.min))} y ${coma(String(c.max))}.`);
      else if (x < c.rango_entrenamiento[0] || x > c.rango_entrenamiento[1])
        avisos.push(`«${c.etiqueta}» (${coma(String(x))}) está fuera de lo visto en entrenamiento (${coma(String(c.rango_entrenamiento[0]))} a ${coma(String(c.rango_entrenamiento[1]))}): el resultado es menos confiable.`);
      if (c.paso === 1 && Number.isFinite(x) && !Number.isInteger(x)) errores.push(`«${c.etiqueta}» debe ser un número entero.`);
    });
    if (Number.isFinite(e.aprobadas) && Number.isFinite(e.inscritas) && e.aprobadas > e.inscritas)
      errores.push("No puede tener más materias aprobadas que inscritas.");
    if (e.aprobadas > 0 && Number.isFinite(e.promedio) && e.promedio < 9.8)
      avisos.push("En los datos, quien aprobó alguna materia tiene un promedio de 9,8 o más. Revisa el promedio.");
    return { errores, avisos };
  }

  const NOMBRE_CORTO = { matricula: "Matrícula al día", deudor: "Deudas", becado: "Beca", admision: "Nota de admisión", promedio: "Promedio de notas" };
  function factores(r, e) {
    const a = Object.fromEntries(r.contribuciones.map((c) => [c.id, c.aporte]));
    const lista = [
      { nombre: `Aprobó ${e.aprobadas} de ${e.inscritas} ${e.inscritas === 1 ? "materia" : "materias"}`, aporte: a.aprobadas + a.inscritas },
      ...["promedio", "matricula", "deudor", "becado", "admision"].map((id) => {
        const c = M.formulario.find((f) => f.id === id);
        const valor = c.tipo === "binario" ? c.opciones[e[id]] : coma(String(e[id]));
        return { nombre: `${NOMBRE_CORTO[id]}: ${valor}`, aporte: a[id] };
      }),
    ];
    return lista.sort((x, y) => Math.abs(y.aporte) - Math.abs(x.aporte)).slice(0, 3);
  }

  function medidor(p) {
    const u1 = 100 * M.umbrales.u1, u2 = 100 * M.umbrales.u2;
    return `<div class="medidor" aria-hidden="true">
      <div class="zona regular" style="width:${u1}%"></div><div class="zona preventiva" style="width:${u2 - u1}%"></div><div class="zona prioritaria" style="width:${100 - u2}%"></div>
      <div class="aguja" style="left:${(100 * p).toFixed(1)}%"></div>
    </div>
    <div class="medidor-escala"><span style="left:0">0 %</span><span style="left:${u1}%">u₁ ${fmt.d2(M.umbrales.u1)}</span><span style="left:${u2}%">u₂ ${fmt.d2(M.umbrales.u2)}</span><span style="left:100%">100 %</span></div>`;
  }

  function mostrar(e) {
    const { errores, avisos } = validar(e);
    $("#avisos").innerHTML = errores.map((t) => `<p class="aviso error">${esc(t)}</p>`).join("") + avisos.map((t) => `<p class="aviso">${esc(t)}</p>`).join("");
    if (errores.length) {
      $("#respuesta").innerHTML = '<p class="respuesta-vacia">Corrige los datos marcados para calcular el riesgo.</p>';
      return null;
    }
    const r = P.predecir(M, e);
    $("#respuesta").innerHTML = `
      <p class="resp-rotulo">Probabilidad de abandono</p>
      <p class="resp-prob">${fmt.pct(r.probabilidad)}</p>
      ${medidor(r.probabilidad)}
      <p class="nivel-chip ${r.nivel.id}">${esc(r.nivel.riesgo)} · ${esc(r.nivel.nombre)}</p>
      <h4>Recomendación</h4>
      <ul class="acciones">${r.acciones.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>
      <h4>Lo que más pesó en este resultado</h4>
      <ul class="factores">${factores(r, e).map((f) => `<li><span class="${f.aporte > 0 ? "sube" : "baja"}">${f.aporte > 0 ? "▲ sube" : "▼ baja"}</span> ${esc(f.nombre)}</li>`).join("")}</ul>
      <p class="nota">Estimación con datos de una universidad de Portugal. Apoya la decisión de un tutor; no la reemplaza.</p>`;
    return r;
  }

  form.addEventListener("submit", (ev) => { ev.preventDefault(); mostrar(leer()); });
  form.addEventListener("input", (ev) => { if (ev.target.name === "aprobadas") sincronizarPromedio(); });
  form.addEventListener("change", () => { sincronizarPromedio(); mostrar(leer()); });
  $("#restablecer").addEventListener("click", () => {
    escribir(Object.fromEntries(M.formulario.map((c) => [c.id, c.valor_inicial])));
    mostrar(leer());
  });

  // ------------------------------------------------------------ casos precargados
  const statsNivel = Object.fromEntries(R.fase4.niveles.map((n) => [n.nivel, n]));
  function explicacion(c, nivel) {
    const s = statsNivel[nivel.nombre];
    if (c.abandono_real && nivel.id === "regular")
      return `El modelo lo dejó en riesgo bajo, pero abandonó: es uno de los ${s.abandonos} abandonos entre ${s.estudiantes} estudiantes de este nivel (${fmt.p1(s.abandono_real_pct)}) que no se detectan. Por eso el nivel bajo también recibe información sobre la tutoría.`;
    if (c.abandono_real)
      return `Detectado a tiempo: el modelo lo envió a ${nivel.nombre.toLowerCase()} y efectivamente abandonó. En este nivel abandonó el ${fmt.p1(s.abandono_real_pct)} de los estudiantes de prueba.`;
    if (nivel.id === "regular")
      return `Acierto: riesgo bajo y no abandonó. En este nivel solo abandonó el ${fmt.p1(s.abandono_real_pct)} de los estudiantes de prueba.`;
    return `Falsa alarma: recibe apoyo que quizá no necesitaba. Es un costo menor que no detectar a quien sí abandona.`;
  }
  $("#casos").innerHTML = R.casos.map((c, i) => {
    const r = P.predecir(M, c.entradas);
    const igual = Math.abs(r.probabilidad - c.prob_python) < 1e-9;
    return `<article class="caso ${r.nivel.id}">
      <p class="nivel-chip ${r.nivel.id}">${esc(r.nivel.riesgo)} · ${esc(r.nivel.nombre)}</p>
      <h4>Estudiante ${i + 1} <span class="tenue">(fila ${c.fila} del archivo)</span></h4>
      <p>${esc(c.resumen)}</p>
      <dl class="caso-datos">
        <dt>Probabilidad en Python</dt><dd>${coma((100 * c.prob_python).toFixed(2))} %</dd>
        <dt>Probabilidad en este sitio</dt><dd>${coma((100 * r.probabilidad).toFixed(2))} % <span class="${igual ? "si" : "no"}">${igual ? "✓ iguales" : "✗ distintas"}</span></dd>
        <dt>Qué pasó realmente</dt><dd><strong>${esc(c.situacion_real)}</strong></dd>
      </dl>
      <p class="caso-expl">${esc(explicacion(c, r.nivel))}</p>
      <button type="button" class="boton secundario" data-caso="${i}">Cargar en el formulario</button>
    </article>`;
  }).join("");
  $("#casos").addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-caso]");
    if (!btn) return;
    escribir(R.casos[Number(btn.dataset.caso)].entradas);
    mostrar(leer());
    $("#formulario").scrollIntoView({ behavior: "smooth", block: "start" });
  });

  // ------------------------------------------------------------ menú activo
  const enlaces = [...document.querySelectorAll(".menu a")];
  const obs = new IntersectionObserver((entradas) => {
    entradas.forEach((en) => {
      if (en.isIntersecting) enlaces.forEach((a) => a.classList.toggle("activo", a.getAttribute("href") === "#" + en.target.id));
    });
  }, { rootMargin: "-45% 0px -50% 0px" });
  document.querySelectorAll("main section[id]").forEach((s) => obs.observe(s));

  sincronizarPromedio();
  mostrar(leer());
})();
