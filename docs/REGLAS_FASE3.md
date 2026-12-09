# Reglas de modelado (fase 3)

**Fijadas el 09/12/2026 a las 01:56, antes de entrenar cualquier modelo.** Todo se decide con **entrenamiento** (para ajustar) y **validación** (para elegir). La **prueba** no se usa en esta fase.

## 1. Regla de referencia (baseline)

La del criterio de éxito: "en riesgo" si aprobó **menos de la mitad** de las materias inscritas en el 1.er semestre, o si no se inscribió en ninguna. No se entrena: se aplica igual en validación y en prueba.

## 2. Modelo

- **Regresión logística** (scikit-learn), con las 7 variables de la fase 2 escaladas.
- **Sin pesos por clase** (decidido el 08/12, ver CRITERIO_EXITO.md), `solver="lbfgs"`, `max_iter=1000`, `random_state=42`.
- **Regularización `C`:** se prueban 0,001, 0,01, 0,1, 1, 10 y 100. Se elige la de **menor pérdida logarítmica (log-loss) en validación**, que mide qué tan buenas son las probabilidades. Si dos empatan (diferencia menor que 0,001), se elige la `C` más pequeña, es decir, el modelo más simple.
- El modelo final queda **entrenado solo con entrenamiento**. No se reentrena con validación, porque los umbrales dependen de sus probabilidades.

## 3. Umbrales

- **u₁:** se prueban los umbrales 0,01, 0,02, …, 0,99 sobre las probabilidades de validación. Entre los que logran **recall ≥ 0,80**, se elige el de **mayor F1**. Si empatan, el más bajo.
- **u₂ = 0,50.** Si u₁ resultara ≥ 0,50, se documenta y se revisa antes de pasar a la fase 4.

## 4. Paso al plan B (decidido solo con validación)

Se cambia a un **árbol de decisión** de profundidad 3, 4 o 5 (elegida por log-loss en validación), con los mismos umbrales, solo si pasa alguna de estas dos cosas:

- ningún umbral logra recall ≥ 0,80 en validación;
- el F1 de la regresión logística en u₁ **no supera** al F1 de la regla de referencia en validación.

Si se cambia, queda escrito aquí con fecha y hora. Una vez vista la prueba (fase 4) ya no se cambia nada.

## Resultado y congelamiento del modelo

- **09/12/2026 02:04**, antes de usar la prueba: se aplicaron las reglas. **C = 1** (menor log-loss en validación; 10 y 100 empatan dentro de 0,001 y se prefiere la más simple). **u₁ = 0,27** (recall 0,803 y F1 0,743 en validación). La regla de referencia logra F1 0,659 en validación, así que **no se necesita el plan B**. **El modelo queda congelado.** Lo que resulte en la prueba no cambia ni el modelo, ni los umbrales, ni el criterio.

## Regla para los casos precargados del sitio (fijada antes de ver la prueba)

- Se eligen **3 estudiantes reales de la partición de prueba**, uno por nivel de recomendación.
- En cada nivel se toma al estudiante cuya probabilidad está **más cerca de la mediana de las probabilidades de ese nivel**. Si dos empatan, el de menor número de fila.
- La elección **no mira si el modelo acertó**: el sitio muestra lo que predijo el modelo y lo que pasó realmente, sea cual sea.
