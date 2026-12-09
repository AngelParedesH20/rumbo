// Prueba de paridad (fase 5): el sitio calcula exactamente lo mismo que Python.
//
// Ejecutar desde la carpeta del proyecto:
//     node verify.mjs
//
// Usa el MISMO predict.js que el sitio, con el model.json exportado, sobre las
// 664 filas de prueba guardadas con la probabilidad que calculó scikit-learn.
// También comprueba que assets/datos.js (lo que carga el sitio) tiene el mismo
// modelo que assets/model.json.

import { readFileSync, writeFileSync } from "node:fs";
import vm from "node:vm";
import predict from "./predict.js";

const leer = (ruta) => JSON.parse(readFileSync(new URL(ruta, import.meta.url), "utf8"));
const modelo = leer("./assets/model.json");
const paridad = leer("./assets/paridad.json");
const reporte = leer("./assets/report.json");

const contexto = { window: {} };
vm.runInNewContext(readFileSync(new URL("./assets/datos.js", import.meta.url), "utf8"), contexto);
const mismoModelo = JSON.stringify(contexto.window.RUMBO_MODELO) === JSON.stringify(modelo);

const TOLERANCIA = 1e-9;
let difMax = 0;
let nivelesIguales = 0;
for (const fila of paridad.filas) {
  const p = predict.probabilidad(modelo, fila.entradas);
  difMax = Math.max(difMax, Math.abs(p - fila.prob_python));
  if (predict.nivel(modelo, p).id === fila.nivel_python) nivelesIguales++;
}

const casos = reporte.casos.map((c) => {
  const p = predict.probabilidad(modelo, c.entradas);
  return { nivel: c.nivel, python: c.prob_python, sitio: p, igual: Math.abs(p - c.prob_python) < TOLERANCIA && predict.nivel(modelo, p).id === c.nivel };
});

const pruebas = [
  { prueba: "datos.js (lo que carga el sitio) tiene el mismo modelo que model.json", ok: mismoModelo },
  { prueba: `Diferencia máxima de probabilidad en las ${paridad.filas.length} filas de prueba menor que 1e-9`, ok: difMax < TOLERANCIA, detalle: difMax.toExponential(2) },
  { prueba: "El nivel de recomendación coincide en todas las filas de prueba", ok: nivelesIguales === paridad.filas.length, detalle: `${nivelesIguales} de ${paridad.filas.length}` },
  { prueba: "Los 3 casos precargados dan en el sitio lo mismo que en Python", ok: casos.every((c) => c.igual), detalle: casos.map((c) => `${c.nivel} ${c.sitio.toFixed(6)}`).join(" · ") },
];

for (const p of pruebas) console.log(p.ok ? "OK   " : "FALLA", p.prueba, p.detalle ? "-> " + p.detalle : "");
const todo = pruebas.every((p) => p.ok);
console.log("Todas las pruebas OK:", todo);

writeFileSync(new URL("./reports/fase5_paridad.json", import.meta.url), JSON.stringify({
  node: process.version, filas: paridad.filas.length, diferencia_maxima: difMax, niveles_iguales: nivelesIguales,
  casos, pruebas, pruebas_ok: todo,
}, null, 2));
process.exit(todo ? 0 : 1);
