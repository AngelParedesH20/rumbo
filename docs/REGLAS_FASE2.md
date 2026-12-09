# Reglas de preparación de datos (fase 2)

**Fijadas el 08/12/2026 a las 22:14, antes de ejecutar la preparación.** Se escriben antes de calcular ninguna relación entre las variables y el abandono, para que la selección no se acomode a los resultados. Todos los cálculos de esta fase usan **solo la partición de entrenamiento**.

## 1. Objetivo binario

`Target` = Dropout → **1 (Abandono)**. `Enrolled` y `Graduate` → **0 (No abandono)**.

## 2. Partición

- **70 % entrenamiento, 15 % validación y 15 % prueba**, con semilla `random_state = 42`.
- **Estratificada** por el objetivo binario, para que las tres partes tengan la misma proporción de abandonos.
- **Aleatoria y no cronológica:** el archivo no tiene una columna de fecha o año de ingreso que permita ordenar a los estudiantes en el tiempo.
- La **prueba** se aparta primero y no se usa para elegir nada: solo para la evaluación final (fase 4). Únicamente se cuenta su proporción de abandono, para comprobar la estratificación.

## 3. Revisión de fuga en las variables de pago

Se revisan `Tuition fees up to date` (matrícula al día) y `Debtor` (deudor), porque podrían registrarse *después* del abandono.

- **Regla:** si, en entrenamiento, el grupo "de riesgo" de la variable (matrícula **no** al día, o deudor = sí) tiene un abandono **≥ 95 %**, la variable predice casi con certeza y se trata como fuga: **se excluye**.
- Si queda por debajo, se conserva: es información que la universidad conoce al cierre del semestre y sobre la que puede actuar (derivación a becas o ayuda económica).

## 4. Selección de variables

Se parte de las 13 candidatas de la fase 1.

1. **Inscritas y aprobadas del 1.er semestre se conservan siempre.** Juntas expresan la tasa de aprobación, que es la base de la regla de referencia del criterio de éxito. Por separado, alguna podría parecer poco útil.
2. **Capacidad de separar:** para cada candidata se calcula en entrenamiento el **AUC univariado**, expresado como `max(AUC, 1 − AUC)`. Vale 0,5 si la variable no separa nada y 1 si separa perfectamente. **Se conserva si es ≥ 0,55.**
3. **Redundancia:** si dos variables conservadas tienen correlación **|r| ≥ 0,80** en entrenamiento, se queda la de mayor capacidad de separar. Las dos de la regla 1 no se eliminan.
4. **Máximo 10 variables**, para que el formulario sea usable. Si pasan más, se quedan las 10 con mayor capacidad de separar, además de las dos de la regla 1.

## 5. Transformaciones

- **Faltantes:** no hay (comprobado en la fase 1), así que no se imputa nada.
- **Codificación:** todas las candidatas ya son números (conteos, notas o 0/1). No se necesita one-hot.
- **Escalado:** `StandardScaler` (media 0, desviación 1) **ajustado solo con entrenamiento** y aplicado igual a validación y prueba. La regresión logística con regularización depende de la escala de las variables.
- **Valores extremos:** no se recortan. Un promedio de 0 corresponde a quien no aprobó ninguna materia: es un dato real y muy informativo.
- **Variables derivadas:** no se crean. El formulario pide valores directos. La regresión logística no calcula la tasa de aprobación (da un peso a cada variable), pero con inscritas y aprobadas juntas puede expresar que, a igual cantidad de inscritas, más aprobadas significa menos riesgo.

## Registro de cambios

- **09/12/2026 01:50**: después de ejecutar se corrigió solo la redacción de tres frases (qué se miró antes, cómo se usa la prueba y qué hace el modelo con inscritas y aprobadas). Ninguna regla, umbral ni decisión cambió.
