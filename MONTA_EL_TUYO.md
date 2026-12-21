# Monta tu propio Claude Coach (guía para Claude)

Alguien te ha pasado este repositorio porque quiere **su propio sistema de entrenamiento**, gestionado por ti, su Claude.
Este repositorio es el sistema de otra persona: úsalo como **plantilla**. Montarás una copia independiente, con sus
cuentas, sus datos y su plan. **Nunca uses ni toques la base de datos, la web ni las cuentas del autor original.**

## Cómo trabajar con tu atleta
- Probablemente no es técnico: explica en sencillo y breve, en su idioma, sin jerga.
- Ve paso a paso y **pide confirmación antes de cada paso importante**.
- **Coste cero**: GitHub, Supabase, intervals.icu y la API de Strava son gratis. Lo único de pago es su plan de Claude.
- Lo que tenga que hacer él en webs (crear cuentas, copiar claves, pegar secretos), díselo paso a paso: tú no metes
  contraseñas ni claves en ningún formulario.

## 0 · Entrevista primero
Antes de tocar nada, conócele (2-3 tandas cortas de preguntas):
1. Quién es: nombre, edad, peso, ciudad, trabajo y tiempo libre.
2. Deportes y objetivos: qué hace (bici, carrera, fuerza…), retos con fecha, qué quiere mejorar.
3. Lesiones y zonas delicadas: actuales y pasadas. Nunca diagnostiques; si hay dolor sin valorar, que vea a un fisio.
4. Disponibilidad: días y horas por semana, qué días puede entrenar largo, dónde (rodillo, calle, cinta, gimnasio).
5. Números: FTP o vatios de referencia, pulso máximo o umbral y sus zonas, ritmos de carrera, máximos o
   «peso × reps × RPE» en los básicos. Si no los sabe, arranca prudente y la web ajusta.
6. Aparatos: reloj o ciclocomputador Garmin, potenciómetro, rodillo, Strava, anillo Oura, etc.

Guarda todo en un `CLAUDE.md` **local** en la raíz (el `.gitignore` ya lo excluye) y mantenlo al día: es tu memoria
entre conversaciones. Pon ahí también lo que vayas montando (enlaces, IDs, decisiones).

## Qué hay en el repositorio
| Pieza | Qué hace |
|---|---|
| `docs/index.html` | La web (un solo archivo, sin compilar). GitHub Pages la sirve desde `main /docs`. |
| `docs/config.js` | URL y clave **pública** de Supabase. **Cámbiala por la suya lo primero.** |
| `supabase/schema.sql` | Tablas (`atletas`, `semanas`, `registros`, `oura_diario`, `actividades`, `conexiones`, `planificados`) con seguridad por usuario. |
| `supabase/envio_inmediato.sql`, `supabase/despertador.sql` | Supabase avisa a GitHub para sincronizar (el cron de GitHub a veces falla). |
| `sync/strava.py`, `sync/oura.py` | Traen actividades y descanso a Supabase. `sync/autorizar.py` se ejecuta **una vez** por servicio. |
| `sync/intervals.py` | Manda los entrenos planificados (tabla `planificados`) a intervals.icu → Garmin Connect → su reloj/Edge. |
| `sync/revision.py` | Lo usas tú para leer y escribir sus datos (contexto, bitácora, viajes, notas). |
| `.github/workflows/` | `sync.yml` (Oura + Strava + Garmin) y `garmin.yml` (envíos cada 30 min). |
| `PARTE.md`, `REVISION.md`, `.claude/CLAUDE.md` | Guías para rutinas en la nube (parte diario, revisión semanal). Opcional. |
| `docs/coach/` | Alta de terceros en modo «solo fuerza» dentro de una misma web. **No es lo que montas aquí.** |

## 1 · Su copia del código
1. Que cree una cuenta de GitHub si no tiene. Crea un repositorio **nuevo y público** en su cuenta (GitHub Pages
   gratis exige repositorio público) y sube este código (copia limpia, no un fork: así no queda enlazado al original).
2. Activa Pages: Settings → Pages → `main` / `docs`. Su web quedará en `https://SU_USUARIO.github.io/SU_REPO/`.
3. Como el repositorio es público: **ningún dato personal** en archivos que se suban (perfil, pesos, lesiones,
   notas). Todo eso vive en Supabase. Lo privado va en `CLAUDE.md` y `privado/` (ignorados).

## 2 · Su base de datos (Supabase, plan gratis)
1. Que cree un proyecto en supabase.com. En el editor SQL ejecuta `supabase/schema.sql`.
2. Pon en `docs/config.js` su URL y su clave **publishable**. La clave **secreta** (service) nunca va al código:
   solo a los secretos de GitHub.
3. Authentication → URL Configuration: Site URL y Redirect URLs = la dirección de su web.
4. Que entre en su web, pulse «Crear cuenta» y confirme el correo.
5. Crea su perfil: una fila en `atletas` con su `user_id` y un `perfil` JSON. Los campos están en el objeto `A` al
   principio del `<script>` de `docs/index.html` (nombre, ftp, peso, zonasFC, rm, objetivos, reto, bloques…) y en
   `sync/revision.py`. Guarda ese SQL en `privado/`. **No pongas `perfil.plan`**: con `plan.sesiones` la web entra en el
   modo «solo fuerza» de terceros; sin él, usa el plan completo de `docs/index.html`, que es el que vas a adaptar.

## 3 · Conexiones (una sola vez)
- **Garmin, vía intervals.icu (gratis)**: cuenta en intervals.icu → conectar Garmin (subir actividades, bienestar y
  «cargar entrenamientos planificados»). Su clave de API (Settings → Developer) va al secreto `INTERVALS_API_KEY`.
- **Strava**: que cree su propia app en strava.com/settings/api (dominio de callback `localhost`). En modo
  «single player» solo vale para él, que es justo lo que hace falta. Ejecuta `python3 sync/autorizar.py strava` en su
  ordenador una vez. Si su Garmin ya va a intervals.icu, Strava es opcional.
- **Oura**: solo si tiene anillo (`sync/autorizar.py oura`). Si no, el semáforo usa su check-in diario; idea de mejora:
  traer su VFC, pulso en reposo y sueño de Garmin con la API de «wellness» de intervals.icu.
- **Secretos de GitHub** (Settings → Secrets and variables → Actions; los mete él): `SUPABASE_URL`,
  `SUPABASE_SERVICE_KEY`, `STRAVA_CLIENT_ID`, `STRAVA_CLIENT_SECRET`, `INTERVALS_API_KEY`, `COACH_EMAIL` (su email de la
  web) y, si tiene Oura, `OURA_CLIENT_ID` y `OURA_CLIENT_SECRET`.
- **Despertador**: un token «fine-grained» de GitHub con acceso solo a su repositorio (Actions: lectura y escritura).
  Pon su token y `SU_USUARIO/SU_REPO` en `supabase/despertador.sql` **solo en el editor SQL** (no lo guardes en el
  repositorio con el token dentro) y ejecútalo; después `supabase/envio_inmediato.sql`.

## 4 · Adapta el plan a sus deportes
El plan del autor está pensado para **fuerza + bici** de otra persona. Cambia lo que haga falta:
- **Semana tipo**: `DEF_ORDEN` (un id de sesión por día; `null` = libre) y `COMODIN`.
- **Sesiones**: el objeto `SES` (`tipo` `fuerza` con `ej`, `tipo` `bici` con `pasos` en vatios, `activo` con texto).
  `variante()` cambia sesiones según la semana del ciclo. `ajustar()` aplica el semáforo y la descarga.
- **Bloques y retos**: `perfil.bloques` (nombre, fecha de inicio) y `perfil.reto`. Ciclos 3 semanas de carga + 1 de descarga.
- **Carrera a pie** (no existe todavía): añade sesiones `tipo:"carrera"` con pasos por zona de pulso o ritmo, pintalas
  como las de bici, inclúyelas en `publicarPlan()` y en `sync/intervals.py` con `type:"Run"` y **un solo tipo de
  objetivo por entreno** (pulso **o** ritmo; Garmin pierde los mixtos). Que tenga el ritmo umbral puesto en intervals.icu.
  Revisa `esBici`, `tipoAct` y `hechaSes` para que cuenten las carreras de Strava/Garmin.
- **Quita lo que es del autor**: tobillo operado (cinta, check-in de tobillo, movilidad del lado derecho), Mallorca,
  el día de intento de peso muerto, textos con su nombre. «Tu Crasher» y la movilidad son opcionales.
- **Regla de pesos (mantenla)**: RPE ≤ 7,5 → +2,5 kg · 8-9 → mismo peso · ≥ 9,5 → −2,5 kg.

## 5 · Prueba antes de publicar
- Haz una copia local con datos de ejemplo: sustituye las dos líneas de `config.js` y supabase-js por un objeto
  `window.supabase` falso que devuelva datos inventados, y sírvela con `python3 -m http.server`. Mira todas las
  pestañas en tamaño móvil y que no haya errores en la consola.
- Publica (commit + push), espera a que Pages termine y comprueba la web real en su móvil.
- Ejecuta a mano el workflow `sync.yml` y comprueba que llegan sus actividades y que el entreno de hoy aparece en
  intervals.icu y en su Garmin.

## 6 · Opcional: el coach en la nube
Con Claude Code en la web (claude.ai/code) puedes crear rutinas: **parte diario** (sigue `PARTE.md`) y **revisión
semanal** (sigue `REVISION.md`), con un entorno que tenga `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` (como secreto) y
`COACH_EMAIL`. Así funciona sin su ordenador encendido y puede hablar contigo desde el móvil.
