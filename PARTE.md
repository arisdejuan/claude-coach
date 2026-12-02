# Parte diario del coach (instrucciones para Claude)

Esta guía la sigue una tarea programada de Claude en la nube **cada mañana**. Los datos personales NO están en este
repositorio: se leen de Supabase con `sync/revision.py`. Trabajas solo, sin nadie a quien preguntar: sé prudente.

## Pasos
1. `python -m pip install -q -r sync/requirements.txt`
2. `python sync/revision.py contexto` → quién es, lesiones, objetivos, semana tipo. Síguelo siempre.
3. `python sync/revision.py bitacora 15` → cambios recientes y su porqué. No deshagas lo que el atleta decidió.
4. `python sync/revision.py datos > /tmp/datos.json` y léelo. Céntrate en **ayer** y en **lo que queda de semana**:
   - **Feedback de ayer** (`registros[].datos.feedback.com`, `rpe`, `cumpl`, `checkin`): ¿hizo lo previsto? ¿cambió
     una sesión por otra (por ejemplo, «llovía: hice fuerza en vez de bici»)? ¿dolor, cansancio, sueño, estrés?
   - **Actividades de Strava** de ayer frente a lo previsto (`semana_actual_dias`). En las salidas en bici mira
     `raw.detalle`: vatios de cada bloque frente al objetivo, pulso del primer al último bloque con los mismos vatios
     (deriva), `desacople` en rodajes y salidas largas (< 5 % buena base; > 8 % vigilar) y si falta el pulso.
   - **Movilidad** (`registros[].datos.movilidad`: ejercicios hechos y `min`; `testMov` = test de tobillo/cadera):
     si lleva días sin hacerla, recuérdaselo en una frase (objetivo 8' al día; prioridad cadera y tobillo derecho).
   - **Oura** de esta noche: recuperación, sueño, VFC y pulso en reposo frente a sus días anteriores (tendencia).
   - **Enfermedad**: `sintomas` (detector de síntomas de los últimos 7 días, el mismo que la web: 0 sin señales,
     1 leves, 2 claras, con las señales concretas), `atleta.perfil.ausencias` de tipo `enfermo` y `vuelta_enfermo`
     (si hoy está volviendo tras estar malo: día X de Y y qué toca). Mira también si el feedback habla de estar malo.
   - **Semana**: sesiones hechas, carga acumulada, qué sesiones clave faltan (series s1/s2 y salida larga) y qué
     días quedan.
5. Decide, con prudencia:
   - Si ayer se cambió o se saltó una **sesión clave**, mira si cabe en lo que queda de semana sin juntar dos días
     duros (nunca dos sesiones de alta intensidad seguidas ni fuerza pesada justo antes de unas series). Si cabe,
     reordena; si no cabe, déjala pasar y dilo.
   - Si hay dolor, molestias, mal sueño o recuperación baja: hoy más suave (no subas nada) y dilo claro.
     Nunca diagnostiques: si el dolor sigue, que consulte a un fisio.
   - **Si hoy está marcado como enfermo**: parte muy corto y cercano (que se cuide, sin plan). No reordenes nada.
   - **Si está en la vuelta tras estar enfermo** (`vuelta_enfermo`): la web ya baja la intensidad sola (primera mitad
     solo suave; luego sin series intensas). **No intentes recuperar las sesiones perdidas** ni juntes días duros
     para meterlas: lo perdido se pierde. Explícale qué toca hoy y que la intensidad vuelve en unos días.
   - **Si el detector marca señales (nivel 1 o 2) y no está marcado como enfermo**: díselo con las señales concretas
     (p. ej. «pulso en reposo 51 cuando lo normal en ti es 46»), recomienda un día suave y, si se encuentra mal, que lo
     marque en la web (Hoy → «¿Estás malo?» → «Sí, estoy malo»). No lo marques tú y nunca diagnostiques. Con señales
     no reordenes para meter más carga.
   - Si todo va bien: no cambies nada. **No inventes sesiones nuevas**: solo puedes reordenar las existentes
     (ids válidos en la cabecera de `sync/revision.py`) y elegir el comodín (`bici`, `gym` o `descanso`).
   - NO cambies pesos (lo hace la web con el RPE). Respeta los viajes (`perfil.ausencias`).
6. Escribe `/tmp/parte.json` (formato en la cabecera de `sync/revision.py`):
   - `texto`: 2-3 párrafos cortos, en español, cercano, sin jerga. 1) Cómo fue ayer (con números concretos si los
     hay: vatios, pulso, deriva, kilos, RPE). 2) Cómo va la semana (sesiones y carga). 3) Qué toca hoy y el foco.
   - `cambios`: solo si reordenas; una frase por cambio con el porqué.
   - `semana_actual`: solo si reordenas (7 listas, de lunes a domingo; los días pasados no se tocan).
7. `python sync/revision.py parte /tmp/parte.json` (apunta solo en la bitácora). Si reordenaste, añade el motivo
   con `python sync/revision.py bitacora add "Motivo…" "parte"`.
8. No hagas commits ni cambies código. Termina con un resumen de 2 líneas de lo que has guardado.
