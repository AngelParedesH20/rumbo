# Decisión y criterio de éxito (fase 1)

**Fijado el 08/12/2026 a las 21:54, antes de dividir los datos y antes de entrenar cualquier modelo.**
No se modifica después de ver resultados. Si hubiera que cambiarlo, se deja constancia aquí con la fecha y el motivo.

## Necesidad y decisión

- **Necesidad:** detectar a tiempo a los estudiantes que van a abandonar la carrera, para darles apoyo antes de que se vayan.
- **Quién decide:** la unidad de tutoría o bienestar estudiantil de la universidad.
- **Cuándo:** al cierre del 1.er semestre.
- **Decisión:** a qué estudiantes asignar tutoría y con qué prioridad. Hay tres niveles: seguimiento regular, tutoría preventiva o intervención prioritaria.
- **Unidad de análisis:** un estudiante.
- **Objetivo del modelo:** Abandono = 1 (`Dropout`). No abandono = 0 (`Enrolled` + `Graduate`).

## Qué cuenta como "detectado"

Un estudiante cuenta como **positivo** si el modelo lo manda a **alguna intervención**, es decir, si su probabilidad de abandono es mayor o igual a *u₁*. La matriz de confusión, el recall, la precisión y el F1 se calculan con ese corte.

## Métrica principal

**Recall (sensibilidad) de la clase Abandono:** de los estudiantes que realmente abandonaron, qué porcentaje mandó el modelo a alguna intervención.

Se eligió el recall porque el error más caro es el falso negativo: un estudiante en riesgo que no recibe apoyo. La exactitud no sirve como métrica principal porque las clases están desbalanceadas (32,1 % abandona). Un modelo que dijera "nadie abandona" acertaría el 67,9 % de las veces y no ayudaría a nadie.

## Criterio de éxito (se evalúa una sola vez, en el conjunto de prueba)

El modelo **cumple** si se dan las dos condiciones:

1. **Recall de Abandono ≥ 0,75** en prueba. Es decir, detecta al menos 3 de cada 4 estudiantes que realmente abandonan.
2. **F1 del modelo > F1 de la regla de referencia** en prueba. Así comprobamos que el modelo aporta más que una regla simple y que el recall no se consigue marcando a todos.

**Regla de referencia (baseline):** marca "en riesgo" a quien aprobó **menos de la mitad** de las materias en que se inscribió en el 1.er semestre. Quien no se inscribió en ninguna materia (180 estudiantes en el archivo) también cuenta como en riesgo.

## Reglas para fijar los umbrales (definidas de antemano)

- ***u₁*** (entrar a alguna intervención): en el conjunto de **validación**, entre los umbrales que logran **recall ≥ 0,80**, se elige el de **mayor F1**. El margen sobre el 0,75 del criterio evita que cumplirlo dependa del azar.
- **Modelo sin pesos por clase**, para que la salida sea una probabilidad real y el corte de 0,50 tenga sentido.
- ***u₂*** (intervención prioritaria): **0,50**, el punto a partir del cual el modelo considera más probable que el estudiante abandone que que no. Si *u₁* resultara mayor o igual a 0,50, se revisa la regla y se documenta aquí.
- El conjunto de **prueba** no se usa para elegir nada: solo para la evaluación final.

## Métricas secundarias (se reportan, pero no deciden)

Precisión, F1, exactitud, área bajo la curva ROC y matriz de confusión completa.

## Registro de cambios

- **08/12/2026 22:12**, todavía sin dividir los datos ni entrenar: se dejó explícito que el modelo va **sin pesos por clase**. No cambia ningún umbral ni el criterio; solo aclara por qué *u₂* = 0,50 es una probabilidad real.
