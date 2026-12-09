/*
 * Rumbo: cálculo del modelo en el navegador.
 *
 * Es la misma fórmula que usa scikit-learn en una regresión logística:
 *   z = intercepto + Σ coeficiente_i · (x_i − media_i) / desviación_i
 *   p = 1 / (1 + e^(−z))
 * Los números (coeficientes, medias, desviaciones y umbrales) vienen de
 * assets/model.json, que genera scripts/fase5_exportar.py.
 *
 * Este mismo archivo lo usa verify.mjs para comprobar que el sitio calcula
 * igual que Python en las 664 filas de prueba.
 */
(function (raiz, fabrica) {
  const api = fabrica();
  if (typeof module === "object" && module.exports) module.exports = api;
  else raiz.RumboPredict = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  function contribuciones(modelo, entradas) {
    return modelo.variables.map(function (v) {
      const x = Number(entradas[v.id]);
      return { id: v.id, valor: x, aporte: v.coeficiente * (x - v.media) / v.desviacion };
    });
  }

  function probabilidad(modelo, entradas) {
    let z = modelo.intercepto;
    for (const c of contribuciones(modelo, entradas)) z += c.aporte;
    return 1 / (1 + Math.exp(-z));
  }

  function nivel(modelo, p) {
    const { u1, u2 } = modelo.umbrales;
    const id = p < u1 ? "regular" : p < u2 ? "preventiva" : "prioritaria";
    return modelo.niveles.find(function (n) { return n.id === id; });
  }

  // Acción concreta según el nivel y los datos del propio caso.
  function recomendacion(modelo, p, e) {
    const n = nivel(modelo, p);
    const pendientes = Math.max(0, e.inscritas - e.aprobadas);
    const problemaPago = Number(e.matricula) === 0 || Number(e.deudor) === 1;
    const motivoPago = [
      Number(e.matricula) === 0 ? "su matrícula no está al día" : null,
      Number(e.deudor) === 1 ? "tiene deudas" : null,
    ].filter(Boolean).join(" y ");
    const acciones = [];

    if (n.id === "regular") {
      acciones.push("Seguimiento regular: no necesita una intervención especial. Informarle sobre la tutoría y los servicios de bienestar disponibles.");
      if (problemaPago) acciones.push("Como " + motivoPago + ", darle información sobre opciones de pago y becas.");
    } else if (n.id === "preventiva") {
      acciones.push("Tutoría preventiva: reunión con un tutor académico en las próximas 2 semanas para armar un plan de estudio del 2.º semestre.");
      if (pendientes > 0) acciones.push("Revisar con el tutor " + (pendientes === 1 ? "la materia que no aprobó" : "las " + pendientes + " materias que no aprobó") + ".");
      if (problemaPago) acciones.push("Derivar también a la oficina de becas y ayuda económica: " + motivoPago + ".");
    } else {
      acciones.push("Intervención prioritaria: asignarle un tutor personal esta misma semana y derivarlo a bienestar estudiantil.");
      if (Number(e.inscritas) === 0) acciones.push("No se inscribió en ninguna materia: contactarlo para saber si sigue en la carrera.");
      else if (Number(e.aprobadas) === 0) acciones.push("No aprobó ninguna materia: revisar con el tutor la carga de materias del 2.º semestre.");
      else if (pendientes > 0) acciones.push("Revisar con el tutor " + (pendientes === 1 ? "la materia que no aprobó" : "las " + pendientes + " materias que no aprobó") + ".");
      if (problemaPago) acciones.push("Derivar a la oficina de becas y ayuda económica: " + motivoPago + ".");
    }
    return { nivel: n, acciones: acciones };
  }

  function predecir(modelo, entradas) {
    const p = probabilidad(modelo, entradas);
    const r = recomendacion(modelo, p, entradas);
    return { probabilidad: p, nivel: r.nivel, acciones: r.acciones, contribuciones: contribuciones(modelo, entradas) };
  }

  return { probabilidad: probabilidad, nivel: nivel, recomendacion: recomendacion, contribuciones: contribuciones, predecir: predecir };
});
