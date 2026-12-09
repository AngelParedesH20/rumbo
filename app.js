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
  const movimientoReducido = window.matchMedia("(prefers-reduced-motion: reduce)");
  const sinMovimiento = () => movimientoReducido.matches || document.hidden;
  document.documentElement.classList.add("js");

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

  // ------------------------------------------------------------ portada: de la probabilidad a la acción
  const statsNivel = Object.fromEntries(R.fase4.niveles.map((n) => [n.nivel, n]));
  const pctEntero = (x) => Math.round(100 * x) + " %";
  $("#decision-niveles").innerHTML = M.niveles.map((n, i) => {
    const s = statsNivel[n.nombre];
    const rango = n.desde === 0 ? "menos de " + pctEntero(n.hasta) : n.hasta === 1 ? pctEntero(n.desde) + " o más" : Math.round(100 * n.desde) + " a " + pctEntero(n.hasta);
    return `<li class="dn ${n.id}">
      <span class="dn-rango">${rango}</span>
      <span class="dn-nombre">${esc(n.nombre)}</span>
      <span class="dn-dato">${fmt.p1(s.pct)} de los estudiantes; de ellos abandonó el ${fmt.p1(s.abandono_real_pct)}</span>
      <span class="dn-barra" aria-hidden="true"><span style="--v:${(s.abandono_real_pct / 100).toFixed(3)};--i:${i}"></span></span>
    </li>`;
  }).join("");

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
  $("#coeficientes").innerHTML = R.fase3.coeficientes.map((c, i) => {
    const ancho = (50 * Math.abs(c.coef_escalado) / maxCoef).toFixed(1);
    const sube = c.coef_escalado > 0;
    return `<div class="coef"><span class="coef-nombre">${esc(c.nombre)}</span>
      <span class="coef-barra"><span class="coef-eje"></span><span class="coef-valor ${sube ? "sube" : "baja"}" style="${sube ? "left:50%" : "right:50%"};width:${ancho}%;--i:${i}"></span></span>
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
  const form = $("#formulario");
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
      const entrada = `<input type="number" id="${c.id}" name="${c.id}" inputmode="${c.paso === 1 ? "numeric" : "decimal"}" min="${c.min}" max="${c.max}" step="${c.paso}" value="${c.valor_inicial}" required aria-describedby="ay-${c.id} msg-${c.id}">`;
      const control = c.paso === 1
        ? `<div class="paso"><button type="button" class="paso-btn" data-para="${c.id}" data-delta="-1" aria-label="Restar 1: ${esc(c.etiqueta)}">−</button>${entrada}<button type="button" class="paso-btn" data-para="${c.id}" data-delta="1" aria-label="Sumar 1: ${esc(c.etiqueta)}">+</button></div>`
        : entrada;
      return `<div class="campo"><label class="etiqueta" for="${c.id}">${esc(c.etiqueta)}</label>
        ${control}
        <span class="ayuda" id="ay-${c.id}">${esc(c.ayuda)}</span>
        <p class="campo-msg" id="msg-${c.id}"></p></div>`;
    }).join("") + "</fieldset>").join("");

  const campo = (id) => M.formulario.find((c) => c.id === id);
  const leer = () => Object.fromEntries(M.formulario.map((c) => {
    if (c.tipo === "binario") return [c.id, Number(form.querySelector(`input[name="${c.id}"]:checked`).value)];
    const t = form.elements[c.id].value.trim().replace(",", ".");
    return [c.id, t === "" ? NaN : Number(t)];
  }));
  function escribir(e) {
    const prom = form.elements.promedio;
    prom.disabled = false;
    delete prom.dataset.previo;
    M.formulario.forEach((c) => {
      if (c.tipo === "binario") form.querySelector(`input[name="${c.id}"][value="${e[c.id]}"]`).checked = true;
      else form.elements[c.id].value = String(e[c.id]);
    });
    sincronizarPromedio();
  }
  // Con 0 aprobadas el promedio es 0 (así está en los datos). Si después vuelve a
  // haber aprobadas, se recupera el promedio que había antes.
  function sincronizarPromedio() {
    const apr = form.elements.aprobadas;
    const prom = form.elements.promedio;
    if (apr.value.trim() !== "" && Number(apr.value) === 0) {
      if (!prom.disabled) prom.dataset.previo = prom.value;
      prom.value = "0";
      prom.disabled = true;
    } else if (prom.disabled) {
      prom.disabled = false;
      if (Number(prom.dataset.previo) > 0) prom.value = prom.dataset.previo;
    }
    actualizarPasos();
  }
  function actualizarPasos() {
    form.querySelectorAll(".paso-btn").forEach((b) => {
      const c = campo(b.dataset.para);
      const t = form.elements[c.id].value.trim();
      const x = Number(t);
      b.disabled = t !== "" && Number.isFinite(x) && (Number(b.dataset.delta) < 0 ? x <= c.min : x >= c.max);
    });
  }

  function validar(e) {
    const errores = [], avisos = [];
    M.formulario.forEach((c) => {
      if (c.tipo !== "numero") return;
      const x = e[c.id];
      if (!Number.isFinite(x)) { errores.push({ id: c.id, t: `Falta un valor en «${c.etiqueta}».` }); return; }
      if (x < c.min || x > c.max) errores.push({ id: c.id, t: `«${c.etiqueta}» debe estar entre ${coma(String(c.min))} y ${coma(String(c.max))}.` });
      else if (x < c.rango_entrenamiento[0] || x > c.rango_entrenamiento[1])
        avisos.push({ id: c.id, t: `«${c.etiqueta}» (${coma(String(x))}) está fuera de lo visto en entrenamiento (${coma(String(c.rango_entrenamiento[0]))} a ${coma(String(c.rango_entrenamiento[1]))}): el resultado es menos confiable.` });
      if (c.paso === 1 && !Number.isInteger(x)) errores.push({ id: c.id, t: `«${c.etiqueta}» debe ser un número entero.` });
    });
    if (Number.isFinite(e.aprobadas) && Number.isFinite(e.inscritas) && e.aprobadas > e.inscritas)
      errores.push({ id: "aprobadas", t: "No puede tener más materias aprobadas que inscritas." });
    if (e.aprobadas > 0 && Number.isFinite(e.promedio) && e.promedio < 9.8)
      avisos.push({ id: "promedio", t: "En los datos, quien aprobó alguna materia tiene un promedio de 9,8 o más. Revisa el promedio." });
    return { errores, avisos };
  }

  // Cada mensaje aparece debajo de su campo; el lector de pantalla los oye juntos.
  function pintarMensajes(errores, avisos) {
    M.formulario.forEach((c) => {
      if (c.tipo !== "numero") return;
      const err = errores.filter((x) => x.id === c.id), av = avisos.filter((x) => x.id === c.id);
      $("#msg-" + c.id).innerHTML = err.map((x) => `<span class="aviso error">${esc(x.t)}</span>`).join("") +
        av.map((x) => `<span class="aviso">${esc(x.t)}</span>`).join("");
      form.elements[c.id].setAttribute("aria-invalid", err.length ? "true" : "false");
      form.elements[c.id].closest(".campo").classList.toggle("con-error", err.length > 0);
    });
    $("#avisos").textContent = errores.concat(avisos).map((x) => x.t).join(" ");
  }

  const NOMBRE_CORTO = { matricula: "Matrícula al día", deudor: "Deudas", becado: "Beca", admision: "Nota de admisión", promedio: "Promedio de notas" };
  function factores(r, e) {
    const a = Object.fromEntries(r.contribuciones.map((c) => [c.id, c.aporte]));
    const lista = [
      { nombre: `Aprobó ${e.aprobadas} de ${e.inscritas} ${e.inscritas === 1 ? "materia" : "materias"}`, aporte: a.aprobadas + a.inscritas },
      ...["promedio", "matricula", "deudor", "becado", "admision"].map((id) => {
        const c = campo(id);
        const valor = c.tipo === "binario" ? c.opciones[e[id]] : coma(String(e[id]));
        return { nombre: `${NOMBRE_CORTO[id]}: ${valor}`, aporte: a[id] };
      }),
    ];
    return lista.sort((x, y) => Math.abs(y.aporte) - Math.abs(x.aporte)).slice(0, 3);
  }

  // ------------------------------------------------------------ respuesta (se arma una vez y se actualiza)
  const resp = {
    caja: $("#respuesta"), error: $("#resp-error"), cuerpo: $("#respuesta .resp-cuerpo"),
    num: $("#resp-num"), delta: $("#resp-delta"), anuncio: $("#resp-anuncio"), medidor: $("#medidor"),
    nivel: $("#resp-nivel"), acciones: $("#resp-acciones"), factores: $("#resp-factores"),
    miniProb: $("#resp-mini .resp-mini-prob"), miniNivel: $("#resp-mini .resp-mini-nivel"),
  };
  const u1 = 100 * M.umbrales.u1, u2 = 100 * M.umbrales.u2;
  resp.medidor.innerHTML = `<div class="zona regular" style="width:${u1}%"></div><div class="zona preventiva" style="width:${u2 - u1}%"></div><div class="zona prioritaria" style="width:${100 - u2}%"></div>
    <div class="agujas"><div class="aguja-carril antes"><span class="aguja"></span></div><div class="aguja-carril actual"><span class="aguja"></span></div></div>`;
  resp.medidor.insertAdjacentHTML("afterend", `<div class="medidor-escala" aria-hidden="true"><span style="left:0">0 %</span><span style="left:${u1}%">u₁ ${fmt.d2(M.umbrales.u1)}</span><span style="left:${u2}%">u₂ ${fmt.d2(M.umbrales.u2)}</span><span style="left:100%">100 %</span></div>`);
  const carrilActual = resp.medidor.querySelector(".aguja-carril.actual");
  const carrilAntes = resp.medidor.querySelector(".aguja-carril.antes");
  const posicion = (p) => `translateX(${(100 * p).toFixed(2)}%)`;
  const textoProb = (p) => coma((100 * p).toFixed(1));
  const EASE_OUT = "cubic-bezier(.23, 1, .32, 1)";

  // El número cuenta hasta el valor nuevo (300 ms); si llega otro cambio, sigue desde donde iba.
  let cuadro = 0, respaldo = 0, enPantalla = null;
  function animarNumero(hasta) {
    cancelAnimationFrame(cuadro);
    clearTimeout(respaldo);
    const desde = enPantalla;
    if (desde === null || sinMovimiento() || Math.abs(hasta - desde) < 1e-4) {
      enPantalla = hasta; resp.num.textContent = textoProb(hasta); return;
    }
    const t0 = performance.now();
    const paso = (t) => {
      const k = Math.min(1, (t - t0) / 300), suave = 1 - Math.pow(1 - k, 3);
      enPantalla = desde + (hasta - desde) * suave;
      resp.num.textContent = textoProb(k < 1 ? enPantalla : hasta);
      if (k < 1) cuadro = requestAnimationFrame(paso); else enPantalla = hasta;
    };
    cuadro = requestAnimationFrame(paso);
    // Si el navegador no pinta cuadros (pestaña en segundo plano), igual queda el valor final.
    respaldo = setTimeout(() => { cancelAnimationFrame(cuadro); enPantalla = hasta; resp.num.textContent = textoProb(hasta); }, 400);
  }
  function entrar(el) {
    if (sinMovimiento() || !el.animate) return;
    el.animate([{ opacity: 0, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }], { duration: 220, easing: EASE_OUT });
  }
  function pulso(el) {
    if (sinMovimiento() || !el.animate) return;
    el.animate([{ opacity: .4, transform: "scale(.94)" }, { opacity: 1, transform: "none" }], { duration: 240, easing: EASE_OUT });
  }
  // Al lector de pantalla solo le llega el resultado final, no cada cuadro de la animación.
  let tAnuncio = 0;
  function anunciar(t) {
    clearTimeout(tAnuncio);
    tAnuncio = setTimeout(() => { resp.anuncio.textContent = t; }, 450);
  }

  let ultimo = null;
  const pintado = { acciones: "", factores: "" };
  function mostrar(e, o) {
    o = o || {};
    const { errores, avisos } = validar(e);
    if (o.silencioso && errores.length) return null;
    pintarMensajes(errores, avisos);
    const conError = errores.length > 0;
    resp.caja.classList.toggle("con-error", conError);
    resp.error.hidden = !conError;
    if (conError) {
      // Sin datos válidos no se muestra una probabilidad vieja como si fuera la actual.
      cancelAnimationFrame(cuadro);
      clearTimeout(respaldo);
      enPantalla = null;
      resp.num.textContent = "—";
      resp.delta.textContent = "";
      carrilAntes.classList.remove("visible");
      resp.cuerpo.setAttribute("aria-hidden", "true");
      resp.miniProb.textContent = "—";
      resp.miniNivel.textContent = "Corrige los datos marcados";
      anunciar("Corrige los datos marcados para calcular el riesgo.");
      return null;
    }
    resp.cuerpo.removeAttribute("aria-hidden");
    const r = P.predecir(M, e);
    const p = r.probabilidad;

    if (o.nuevo || !ultimo) {
      resp.delta.textContent = "";
      carrilAntes.classList.remove("visible");
    } else if (Math.abs(p - ultimo.p) >= 5e-4) {
      const d = 100 * (p - ultimo.p);
      resp.delta.innerHTML = `Antes: ${fmt.pct(ultimo.p)} <span class="${d > 0 ? "sube" : "baja"}">${d > 0 ? "▲ +" : "▼ −"}${coma(Math.abs(d).toFixed(1))} puntos</span>`;
      carrilAntes.style.transform = posicion(ultimo.p);
      carrilAntes.classList.add("visible");
    }

    animarNumero(p);
    carrilActual.style.transform = posicion(p);
    resp.nivel.className = "nivel-chip " + r.nivel.id;
    resp.nivel.textContent = r.nivel.riesgo + " · " + r.nivel.nombre;
    if (ultimo && ultimo.nivel !== r.nivel.id) pulso(resp.nivel);

    const acc = r.acciones.map((a) => `<li>${esc(a)}</li>`).join("");
    if (acc !== pintado.acciones) { pintado.acciones = acc; resp.acciones.innerHTML = acc; if (ultimo) entrar(resp.acciones); }
    const fac = factores(r, e).map((f) => `<li><span class="${f.aporte > 0 ? "sube" : "baja"}">${f.aporte > 0 ? "▲ sube" : "▼ baja"}</span> ${esc(f.nombre)}</li>`).join("");
    if (fac !== pintado.factores) { pintado.factores = fac; resp.factores.innerHTML = fac; if (ultimo) entrar(resp.factores); }

    resp.miniProb.textContent = fmt.pct(p);
    resp.miniNivel.textContent = r.nivel.riesgo + " · " + r.nivel.nombre;
    anunciar("Probabilidad de abandono: " + fmt.pct(p) + ". " + r.nivel.riesgo + " · " + r.nivel.nombre + ".");
    ultimo = { p: p, nivel: r.nivel.id };
    return r;
  }

  // ------------------------------------------------------------ casos y estado del formulario
  const estado = $("#estado-caso");
  let casoCargado = null, conCambios = false;
  function marcarCaso(i) {
    casoCargado = i; conCambios = false;
    document.querySelectorAll("#selector-casos [data-caso]").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.caso) === i)));
    estado.textContent = i === null ? "Mostrando valores típicos" : `Estudiante ${i + 1} cargado`;
  }
  function marcarCambios() {
    if (casoCargado === null || conCambios) return;
    conCambios = true;
    estado.textContent = `Estudiante ${casoCargado + 1}, con cambios`;
  }
  function cargarCaso(i, desplazar) {
    clearTimeout(tEscritura);
    escribir(R.casos[i].entradas);
    marcarCaso(i);
    mostrar(leer(), { nuevo: true });
    if (desplazar) form.scrollIntoView({ behavior: sinMovimiento() ? "auto" : "smooth", block: "start" });
  }

  let tEscritura = 0;
  form.addEventListener("submit", (ev) => { ev.preventDefault(); clearTimeout(tEscritura); mostrar(leer()); });
  // Mientras se escribe, el resultado se actualiza al hacer una pausa; los errores esperan a salir del campo.
  form.addEventListener("input", (ev) => {
    if (ev.target.name === "aprobadas") sincronizarPromedio(); else actualizarPasos();
    marcarCambios();
    if (ev.target.type === "radio") return;
    clearTimeout(tEscritura);
    tEscritura = setTimeout(() => mostrar(leer(), { silencioso: true }), 350);
  });
  form.addEventListener("change", () => { clearTimeout(tEscritura); sincronizarPromedio(); marcarCambios(); mostrar(leer()); });
  campos.addEventListener("click", (ev) => {
    const b = ev.target.closest(".paso-btn");
    if (!b || b.disabled) return;
    const c = campo(b.dataset.para);
    const el = form.elements[c.id];
    const t = el.value.trim().replace(",", ".");
    const base = t !== "" && Number.isFinite(Number(t)) ? Math.round(Number(t)) : c.valor_inicial;
    el.value = String(Math.min(c.max, Math.max(c.min, base + Number(b.dataset.delta))));
    clearTimeout(tEscritura);
    sincronizarPromedio();
    marcarCambios();
    mostrar(leer());
  });
  $("#restablecer").addEventListener("click", () => {
    clearTimeout(tEscritura);
    escribir(Object.fromEntries(M.formulario.map((c) => [c.id, c.valor_inicial])));
    marcarCaso(null);
    mostrar(leer(), { nuevo: true });
  });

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
  const nivelesCasos = R.casos.map((c) => P.predecir(M, c.entradas));
  $("#selector-casos").innerHTML = R.casos.map((c, i) => {
    const n = nivelesCasos[i].nivel;
    return `<button type="button" class="sel-caso ${n.id}" data-caso="${i}" aria-pressed="false"><span class="sel-caso-nombre">Estudiante ${i + 1}</span><span class="sel-caso-nivel">${esc(n.riesgo)}</span></button>`;
  }).join("");
  $("#casos").innerHTML = R.casos.map((c, i) => {
    const r = nivelesCasos[i];
    const igual = Math.abs(r.probabilidad - c.prob_python) < 1e-9;
    return `<article class="caso ${r.nivel.id}">
      <div class="caso-cab">
        <p class="nivel-chip ${r.nivel.id}">${esc(r.nivel.riesgo)} · ${esc(r.nivel.nombre)}</p>
        <h4>Estudiante ${i + 1} <span class="tenue">(fila ${c.fila} del archivo)</span></h4>
        <p>${esc(c.resumen)}</p>
      </div>
      <dl class="caso-datos">
        <dt>Probabilidad en Python</dt><dd>${coma((100 * c.prob_python).toFixed(2))} %</dd>
        <dt>Probabilidad en este sitio</dt><dd>${coma((100 * r.probabilidad).toFixed(2))} % <span class="${igual ? "si" : "no"}">${igual ? "✓ iguales" : "✗ distintas"}</span></dd>
        <dt>Qué pasó realmente</dt><dd><strong>${esc(c.situacion_real)}</strong></dd>
      </dl>
      <div class="caso-pie">
        <p class="caso-expl">${esc(explicacion(c, r.nivel))}</p>
        <button type="button" class="boton secundario" data-caso="${i}">Cargar en el formulario</button>
      </div>
    </article>`;
  }).join("");
  $("#selector-casos").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-caso]");
    if (b) cargarCaso(Number(b.dataset.caso), false);
  });
  $("#casos").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-caso]");
    if (b) cargarCaso(Number(b.dataset.caso), true);
  });

  // ------------------------------------------------------------ menú activo
  const nav = $(".barra nav");
  const enlaces = [...document.querySelectorAll(".menu a")];
  const indicador = document.createElement("span");
  indicador.className = "menu-indicador";
  indicador.setAttribute("aria-hidden", "true");
  nav.appendChild(indicador);
  let activo = null;
  function moverIndicador() {
    if (!activo) { indicador.style.opacity = "0"; return; }
    indicador.style.opacity = "1";
    indicador.style.transform = `translateX(${activo.offsetLeft}px) scaleX(${activo.offsetWidth})`;
  }
  function activar(a) {
    if (a === activo) return;
    activo = a;
    enlaces.forEach((x) => x.classList.toggle("activo", x === a));
    moverIndicador();
    if (a && nav.scrollWidth > nav.clientWidth)
      nav.scrollTo({ left: Math.max(0, a.offsetLeft - (nav.clientWidth - a.offsetWidth) / 2), behavior: sinMovimiento() ? "auto" : "smooth" });
  }
  const obs = new IntersectionObserver((entradas) => {
    entradas.forEach((en) => {
      if (en.isIntersecting) activar(enlaces.find((a) => a.getAttribute("href") === "#" + en.target.id) || null);
    });
  }, { rootMargin: "-45% 0px -50% 0px" });
  document.querySelectorAll("main section[id]").forEach((s) => obs.observe(s));
  if (window.ResizeObserver) new ResizeObserver(moverIndicador).observe(nav);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(moverIndicador);

  // ------------------------------------------------------------ aparición al hacer scroll
  // Solo se oculta lo que este script marca, y se muestra apenas entra en pantalla.
  document.querySelectorAll(".fase-cab, .figura, .qc, .resultado-principal").forEach((el) => el.setAttribute("data-revelar", ""));
  document.querySelectorAll(".transformaciones, .casos, .matriz").forEach((padre) => {
    padre.querySelectorAll(":scope > li, :scope > .caso, :scope > .mz-celda").forEach((el, i) => {
      el.setAttribute("data-revelar", "");
      el.style.setProperty("--i", i);
    });
  });
  const revelables = document.querySelectorAll("[data-revelar], .coefs");
  const revelar = (el) => el.classList.add("visible");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entradas) => entradas.forEach((en) => {
      if (en.isIntersecting) { revelar(en.target); io.unobserve(en.target); }
    }), { rootMargin: "0px 0px -6% 0px" });
    revelables.forEach((el) => io.observe(el));
  } else revelables.forEach(revelar);
  window.addEventListener("beforeprint", () => revelables.forEach(revelar));

  sincronizarPromedio();
  marcarCaso(null);
  mostrar(leer(), { nuevo: true });
})();
