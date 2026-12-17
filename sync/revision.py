"""Revisión semanal del coach (la usa una tarea programada de Claude en la nube cada domingo).

Variables: SUPABASE_URL, SUPABASE_SERVICE_KEY, COACH_EMAIL

  python sync/revision.py datos              → imprime en JSON lo necesario para revisar la semana
  python sync/revision.py guardar nota.json  → guarda la nota del coach (y ajustes) para que salga en la web
  python sync/revision.py parte parte.json   → guarda el parte diario de la mañana (y reordena lo que queda de semana)
  python sync/revision.py contexto           → imprime el contexto del atleta (lesiones, objetivos, preferencias…)
  python sync/revision.py contexto_guardar archivo.md → reemplaza ese contexto (solo si el atleta lo pide)
  python sync/revision.py ausencia list
  python sync/revision.py ausencia add DESDE HASTA TIPO "nota"   (TIPO: sinbici, gym, nada, vacas, esqui, enfermo)
  python sync/revision.py ausencia del DESDE
  python sync/revision.py rm NOMBRE KG [OBJETIVO]  → guarda un máximo (1RM) y su objetivo (p. ej. rm banca 115 120)
  python sync/revision.py intento FECHA [KG] [LEVANTAMIENTO] [EJERCICIO] → día de intento de máximo (p. ej. intento 2027-02-01 200 pesoMuerto "Peso muerto")
  python sync/revision.py intento del        → quita el día de intento
  python sync/revision.py bitacora [N]       → últimas N entradas de la bitácora del coach (qué se cambió y por qué)
  python sync/revision.py bitacora add "texto" [origen]   → apunta una entrada (origen: móvil, revisión, ordenador…)

Formato de nota.json:
{
  "texto": "Resumen y consejos (párrafos separados por línea en blanco)",
  "ajustes": ["Ajuste 1", "Ajuste 2"],                 # opcional, lista corta
  "objetivoSemana": "Objetivo de la semana que empieza", # opcional
  "objetivoMes": "…",                                   # opcional
  "semana_siguiente": {"dias": [["fa","z2"],["s1"],[],["fb"],["s2"],["larga"],["com"]]}  # opcional
}
Formato de parte.json (parte diario, ver PARTE.md):
{
  "texto": "Parte de hoy (2-3 párrafos cortos)",
  "cambios": ["Salida larga movida al domingo: el sábado hiciste fuerza por la lluvia"],   # opcional
  "semana_actual": {"dias": [[...7 listas...]], "comodin": "bici|gym|descanso"}            # opcional
}
Los días ya pasados de semana_actual no se tocan (se conservan como estaban).

Ids válidos de sesión: fa, fb (fuerza), s1, s2 (rodillo series), z2 (rodillo Z2 opcional),
pil (pilates, solo si el atleta lo pide), larga (salida larga), com (comodín). Un día libre = lista vacía [].
"""
import datetime as dt
import json
import math
import os
import statistics
import sys

from comun import actualizar, ahora, comprobar_entorno, guardar, leer, usuario_por_email

IDS = {"fa", "fb", "s1", "s2", "z2", "pil", "larga", "com"}
TIPOS_AUS = {"sinbici": "Sin bici · gimnasio completo", "gym": "Viaje con gimnasio", "nada": "Viaje sin gimnasio", "vacas": "Vacaciones / descanso",
             "esqui": "Esquí", "enfermo": "Enfermo"}


def lunes(d):
    return d - dt.timedelta(days=d.weekday())


def usuario():
    comprobar_entorno("COACH_EMAIL")
    u = usuario_por_email(os.environ["COACH_EMAIL"])
    if not u:
        raise SystemExit("No encuentro el usuario de COACH_EMAIL")
    return u["id"]


# Detector de síntomas (el mismo que la web; Oura no da su «Symptom Radar» por la API): media de las 3 últimas
# noches frente a lo normal en el atleta (mediana de las noches de hace 7 a 66 días; dispersión robusta = 1,4826 × MAD).
# nivel 0 sin señales · 1 leves · 2 claras.
UMBRALES = {  # señal: (sentido, umbral leve, umbral fuerte) en función de la desviación típica sd
    "fc": (1, lambda sd: max(2.5, 1.2 * sd), lambda sd: max(4.5, 2.2 * sd)),
    "vfc": (-1, lambda sd: max(0.12, sd), lambda sd: max(0.25, 1.75 * sd)),     # en logaritmo
    "temp": (1, lambda sd: max(0.3, 1.5 * sd), lambda sd: max(0.6, 3 * sd)),
    "resp": (1, lambda sd: max(0.5, 1.5 * sd), lambda sd: max(1.0, 3 * sd)),
}
NOMBRES = {"fc": "pulso en reposo", "vfc": "VFC", "temp": "temperatura", "resp": "respiración"}


def _valor(k, x):
    if not x:
        return None
    if k == "fc":
        return x.get("fc_reposo") or None
    if k == "vfc":
        return math.log(x["vfc"]) if x.get("vfc") else None
    if k == "temp":
        return x.get("temperatura")
    return x.get("resp") or None


def detector(filas, hoy, dias=7):
    por = {f["fecha"][:10]: f for f in filas}
    out = []
    for atras in range(dias - 1, -1, -1):
        D = hoy - dt.timedelta(days=atras)
        o = por.get(D.isoformat())
        if not o:
            continue
        if o.get("reposo"):
            out.append({"fecha": D.isoformat(), "nivel": 2, "senales": ["Modo descanso activado en Oura"]})
            continue
        P, sen = {}, []
        for k, (signo, leve, fuerte) in UMBRALES.items():
            if _valor(k, o) is None:
                continue
            def serie(a, b):
                v = [_valor(k, por.get((D - dt.timedelta(days=d)).isoformat())) for d in range(a, b + 1)]
                return [x for x in v if x is not None]
            ult, base = serie(0, 2), serie(7, 66)
            if len(base) < 10:
                continue
            m = statistics.median(base)
            sd = 1.4826 * statistics.median([abs(x - m) for x in base])
            v = sum(ult) / len(ult)
            dif = signo * (v - m)
            P[k] = 2 if dif >= fuerte(sd) else 1 if dif >= leve(sd) else 0
            if P[k]:
                vv, mm = (round(math.exp(v)), round(math.exp(m))) if k == "vfc" else (round(v, 1), round(m, 1))
                sen.append(f"{NOMBRES[k]} {vv} (lo normal: {mm})" + (" fuerte" if P[k] == 2 else ""))
        n, pts = sum(1 for p in P.values() if p), sum(P.values())
        nivel = 2 if (pts >= 4 or n >= 3 or (P.get("temp") == 2 and n >= 2)) else \
            1 if (n >= 2 or P.get("temp") == 2 or P.get("resp") == 2) else 0
        out.append({"fecha": D.isoformat(), "nivel": nivel, "senales": sen})
    return out


def vuelta_enfermo(ausencias, hoy):
    """Vuelta tras estar enfermo (igual que la web): dura tantos días como estuvo malo (3-7);
    la primera mitad solo suave y el resto sin series intensas."""
    pasadas = sorted([a for a in ausencias or [] if a.get("tipo") == "enfermo" and a["hasta"] < hoy.isoformat()],
                     key=lambda a: a["hasta"], reverse=True)
    if not pasadas:
        return None
    e = pasadas[0]
    malo = (dt.date.fromisoformat(e["hasta"]) - dt.date.fromisoformat(e["desde"])).days + 1
    largo = min(7, max(3, malo))
    dia = (hoy - dt.date.fromisoformat(e["hasta"])).days
    if dia < 1 or dia > largo:
        return None
    return {"dia": dia, "de": largo, "dias_enfermo": malo,
            "hoy": "solo suave" if dia <= largo // 2 else "ámbar y sin series intensas"}


def datos():
    uid = usuario()
    hoy = dt.date.today()
    L = lunes(hoy)
    desde = (hoy - dt.timedelta(days=28)).isoformat()
    atleta = leer("atletas", f"user_id=eq.{uid}&select=nombre,perfil")
    acts = leer("actividades", f"user_id=eq.{uid}&fecha=gte.{desde}&select=fecha,tipo,nombre,duracion_s,"
                "distancia_m,desnivel_m,potencia_media,potencia_norm,fc_media,fc_max,carga,raw&order=fecha")
    out = {
        "hoy": hoy.isoformat(),
        "lunes_esta_semana": L.isoformat(),
        "lunes_semana_siguiente": (L + dt.timedelta(days=7)).isoformat(),
        "nota": "Semanas: si no hay fila, se usa la semana tipo (fa,s1,[libre],fb,s2,larga,com con z2 el día de fa; el miércoles queda libre para que el atleta coloque lo que haga falta). "
                "registros: feedback (rpe, cumpl, com), checkin (piernas y tobillo/rodilla de 1 a 5: 1 = molestan/cargadas, 5 = perfectos), pesos reales, rpeEj, sets. "
                "actividades: carga = TSS estimado; raw.detalle (salidas en bici) = vueltas [{s segundos, w vatios, fc pulso medio, "
                "fcmax}], bloques de trabajo (≥88 % FTP) [{reps, s, w, fc, fc_ini, fc_fin}], desacople % (Pa:HR, deriva del pulso "
                "frente a vatios entre 1.ª y 2.ª mitad; <5 % buena base) y con_pulso. "
                "semana_actual_dias = lo que hay previsto cada día de esta semana (lunes → domingo). atleta.perfil.contexto = quién es y sus lesiones/objetivos (léelo SIEMPRE). "
                "atleta.perfil.ausencias = viajes/vacaciones [{tipo,desde,hasta,nota}]: esos días la web ya adapta las sesiones "
                "y una semana con 3+ días fuera cuenta como descarga (el ciclo 3+1 se reinicia). Excepción: tipo sinbici (sin bici pero con "
                "gimnasio completo) = entreno normal: fuerza igual y cada sesión de bici pasa a máquina con la misma estructura "
                "(por pulso y RPE); no cuenta como semana fuera ni para la descarga. "
                "atleta.perfil.intento = día de intento de máximo {fecha, lift, kg, ej}: ese día la web pone la sesión 🎯 en lugar de la "
                "fuerza (no lo verás en semana_actual_dias); las 4 semanas antes ese levantamiento va con la barra del intento y en los 6 días "
                "antes y después sale de las demás sesiones. Cuida esa semana: el día antes descanso o rodaje suave, nada de series duras "
                "ni salida larga justo antes. Para moverlo (si el atleta lo pide o cae en un viaje): revision.py intento FECHA. "
                "atleta.perfil.bitacora = historial de cambios y su porqué (web, móvil, revisiones): léelo antes de decidir. "
                "oura: resp = respiraciones/min, temp_tend = tendencia de temperatura, reposo = Modo descanso de Oura activado. "
                "sintomas = detector de síntomas de los últimos 7 días (igual que la web): nivel 0 sin señales, 1 leves (ámbar), "
                "2 claras (rojo); compara la media de las 3 últimas noches con lo normal en el atleta. vuelta_enfermo = si "
                "hoy está en la vuelta tras una ausencia «enfermo» (la web ya baja la intensidad sola).",
        "atleta": atleta[0] if atleta else {},
        "semanas": leer("semanas", f"user_id=eq.{uid}&semana=gte.{(L - dt.timedelta(days=21)).isoformat()}&select=semana,datos&order=semana"),
        "registros": leer("registros", f"user_id=eq.{uid}&fecha=gte.{desde}&select=fecha,datos&order=fecha"),
        "oura": leer("oura_diario", f"user_id=eq.{uid}&fecha=gte.{desde}&select=fecha,readiness,sueno_score,sueno_horas,vfc,fc_reposo,temperatura,"
                     "resp:raw->resp,temp_tend:raw->temp_tend,reposo:raw->reposo&order=fecha"),
        "sintomas": detector(leer("oura_diario", f"user_id=eq.{uid}&fecha=gte.{(hoy - dt.timedelta(days=75)).isoformat()}"
                                  "&select=fecha,vfc,fc_reposo,temperatura,resp:raw->resp,reposo:raw->reposo&order=fecha"), hoy),
        "vuelta_enfermo": vuelta_enfermo(((atleta[0] if atleta else {}).get("perfil") or {}).get("ausencias"), hoy),
        "actividades": acts,
        "semana_actual_dias": dias_semana(uid, L)[0],
        "planificados": leer("planificados", f"user_id=eq.{uid}&fecha=gte.{hoy.isoformat()}&select=fecha,titulo,dur_min,extra&order=fecha"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))


def guardar_nota(ruta):
    uid = usuario()
    n = json.load(open(ruta, encoding="utf-8"))
    if not (n.get("texto") or "").strip():
        raise SystemExit("La nota necesita 'texto'")
    hoy = dt.date.today()
    sig = lunes(hoy) + dt.timedelta(days=7) if hoy.weekday() >= 5 else lunes(hoy)
    perfil = (leer("atletas", f"user_id=eq.{uid}&select=perfil")[0]["perfil"]) or {}
    perfil["notaCoach"] = {"fecha": hoy.isoformat(), "semana": sig.isoformat(),
                           "texto": n["texto"].strip(), "ajustes": [str(a) for a in n.get("ajustes", [])][:8]}
    for k in ("objetivoSemana", "objetivoMes"):
        if n.get(k):
            perfil[k] = str(n[k])
    ss = n.get("semana_siguiente")
    apuntar(perfil, f"Nota del coach para la semana del {sig}" + (" y semana reordenada" if ss and ss.get("dias") else "")
            + (": " + "; ".join(str(a) for a in n.get("ajustes", [])[:4]) if n.get("ajustes") else ""))
    actualizar("atletas", f"user_id=eq.{uid}", {"perfil": perfil})
    print("Nota guardada para la semana del", sig)

    ss = n.get("semana_siguiente")
    if ss and ss.get("dias"):
        dias = ss["dias"]
        if len(dias) != 7 or any(i not in IDS for d in dias for i in d):
            raise SystemExit(f"semana_siguiente.dias no válida: {dias}")
        previa = leer("semanas", f"user_id=eq.{uid}&semana=eq.{sig.isoformat()}&select=datos")
        d = (previa[0]["datos"] if previa else {}) or {}
        d.update({"dias": dias, "comodin": ss.get("comodin") or d.get("comodin") or "bici"})
        guardar("semanas", [{"user_id": uid, "semana": sig.isoformat(), "datos": d, "actualizado": ahora()}], "user_id,semana")
        print("Semana", sig, "reorganizada:", dias)


DEF_DIAS = [["fa", "z2"], ["s1"], [], ["fb"], ["s2"], ["larga"], ["com"]]


def dias_semana(uid, L):
    """Días de la semana del lunes L (7 listas de ids) y los datos guardados de esa semana."""
    previa = leer("semanas", f"user_id=eq.{uid}&semana=eq.{L.isoformat()}&select=datos")
    d = (previa[0]["datos"] if previa else {}) or {}
    if d.get("dias"):
        return d["dias"], d
    orden = d.get("orden") or [x[0] if x else None for x in DEF_DIAS]
    seg = d.get("segunda") or [("z2" if i == orden.index("fa") else None) if "fa" in orden else None for i in range(7)]
    return [[x for x in (orden[i], seg[i]) if x] for i in range(7)], d


def guardar_parte(ruta):
    uid = usuario()
    n = json.load(open(ruta, encoding="utf-8"))
    if not (n.get("texto") or "").strip():
        raise SystemExit("El parte necesita 'texto'")
    hoy = dt.date.today()
    L = lunes(hoy)
    p = perfil_de(uid)
    cambios = [str(a) for a in n.get("cambios", [])][:6]
    sa = n.get("semana_actual")
    if sa and sa.get("dias"):
        dias = sa["dias"]
        if len(dias) != 7 or any(i not in IDS for d in dias for i in d):
            raise SystemExit(f"semana_actual.dias no válida: {dias}")
        antes, d = dias_semana(uid, L)
        k = hoy.weekday()
        dias = antes[:k] + dias[k:]          # lo ya pasado no se toca
        d.update({"dias": dias, "comodin": sa.get("comodin") or d.get("comodin") or "bici"})
        d.pop("orden", None); d.pop("segunda", None)
        guardar("semanas", [{"user_id": uid, "semana": L.isoformat(), "datos": d, "actualizado": ahora()}], "user_id,semana")
        print("Semana", L, "reorganizada:", dias)
    p["parte"] = {"fecha": hoy.isoformat(), "texto": n["texto"].strip(), "cambios": cambios}
    apuntar(p, "Parte del día" + (": " + "; ".join(cambios) if cambios else " (sin cambios)"), "parte")
    actualizar("atletas", f"user_id=eq.{uid}", {"perfil": p})
    print("Parte guardado para", hoy)


def apuntar(p, texto, origen="Claude"):
    """Añade una línea a la bitácora del coach (se guardan las 150 últimas)."""
    b = p.get("bitacora") or []
    b.append({"fecha": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "origen": origen, "texto": texto.strip()})
    p["bitacora"] = b[-150:]


def bitacora(args):
    uid = usuario()
    p = perfil_de(uid)
    if args and args[0] == "add" and len(args) >= 2:
        apuntar(p, args[1], args[2] if len(args) > 2 else "Claude")
        actualizar("atletas", f"user_id=eq.{uid}", {"perfil": p})
        print("Apuntado en la bitácora")
        return
    n = int(args[0]) if args and args[0].isdigit() else 20
    for e in (p.get("bitacora") or [])[-n:]:
        print(f"{e['fecha'][:16].replace('T', ' ')} · {e.get('origen', '')} · {e['texto']}")
    if not p.get("bitacora"):
        print("(bitácora vacía)")


def perfil_de(uid):
    return (leer("atletas", f"user_id=eq.{uid}&select=perfil")[0]["perfil"]) or {}


def contexto(args):
    uid = usuario()
    p = perfil_de(uid)
    if args and args[0] == "guardar":
        texto = open(args[1], encoding="utf-8").read().strip()
        if len(texto) < 50:
            raise SystemExit("Contexto demasiado corto")
        p["contexto"] = texto
        apuntar(p, "Contexto del atleta actualizado")
        actualizar("atletas", f"user_id=eq.{uid}", {"perfil": p})
        print("Contexto guardado (", len(texto), "caracteres )")
    else:
        print(p.get("contexto") or "(sin contexto guardado)")


def rm(args):
    """Guarda un 1RM (y opcionalmente su objetivo) en el perfil. Nombres: sentadilla, pesoMuerto, press, banca…"""
    if len(args) < 2:
        raise SystemExit(__doc__)
    uid = usuario()
    p = perfil_de(uid)
    nombre, kg = args[0], float(args[1].replace(",", "."))
    p.setdefault("rm", {})[nombre] = kg
    p.setdefault("rmInicial", {}).setdefault(nombre, kg)
    texto = f"Máximo de {nombre}: {kg:g} kg"
    if len(args) > 2:
        p.setdefault("objetivos", {})[nombre] = float(args[2].replace(",", "."))
        texto += f" (objetivo {args[2]} kg)"
    apuntar(p, texto)
    actualizar("atletas", f"user_id=eq.{uid}", {"perfil": p})
    print("Guardado:", texto)


def intento(args):
    """Día de intento de máximo: intento FECHA [KG] [LEVANTAMIENTO] [EJERCICIO] · intento del"""
    if not args:
        raise SystemExit(__doc__)
    uid = usuario()
    p = perfil_de(uid)
    if args[0] == "del":
        p.pop("intento", None)
        texto = "Día de intento de máximo quitado"
    else:
        dt.date.fromisoformat(args[0])
        i = dict(p.get("intento") or {})
        i["fecha"] = args[0]
        if len(args) > 1:
            i["kg"] = float(args[1].replace(",", "."))
        if len(args) > 2:
            i["lift"] = args[2]
        if len(args) > 3:
            i["ej"] = args[3]
        if not i.get("kg") or not i.get("lift"):
            raise SystemExit("Falta KG y LEVANTAMIENTO (sentadilla, pesoMuerto, press, banca)")
        p["intento"] = i
        texto = f"Intento de {i['lift']} {i['kg']:g} kg el {i['fecha']}" + (f" ({i['ej']})" if i.get("ej") else "")
    apuntar(p, texto)
    actualizar("atletas", f"user_id=eq.{uid}", {"perfil": p})
    print("Guardado:", texto)


def ausencia(args):
    uid = usuario()
    p = perfil_de(uid)
    lista = p.get("ausencias") or []
    if not args or args[0] == "list":
        for a in sorted(lista, key=lambda x: x["desde"]):
            print(f"{a['desde']} → {a['hasta']} · {TIPOS_AUS.get(a['tipo'], a['tipo'])} · {a.get('nota', '')}")
        if not lista:
            print("(ninguna)")
        return
    if args[0] == "add" and len(args) >= 4:
        desde, hasta, tipo = args[1], args[2], args[3]
        dt.date.fromisoformat(desde), dt.date.fromisoformat(hasta)
        if tipo not in TIPOS_AUS or hasta < desde:
            raise SystemExit(f"Revisa tipo ({', '.join(TIPOS_AUS)}) y fechas")
        lista.append({"tipo": tipo, "desde": desde, "hasta": hasta, "nota": " ".join(args[4:])})
    elif args[0] == "del" and len(args) >= 2:
        antes = len(lista)
        lista = [a for a in lista if a["desde"] != args[1]]
        if len(lista) == antes:
            raise SystemExit("No hay ninguna ausencia que empiece ese día")
    else:
        raise SystemExit(__doc__)
    p["ausencias"] = lista
    apuntar(p, f"Ausencia {'añadida' if args[0] == 'add' else 'quitada'}: " + (
        f"{TIPOS_AUS[args[3]]} del {args[1]} al {args[2]} {' '.join(args[4:])}".strip() if args[0] == "add" else f"la que empezaba el {args[1]}"))
    actualizar("atletas", f"user_id=eq.{uid}", {"perfil": p})
    print("Ausencias guardadas:", len(lista))


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "datos":
        datos()
    elif len(sys.argv) >= 3 and sys.argv[1] == "parte":
        guardar_parte(sys.argv[2])
    elif len(sys.argv) >= 3 and sys.argv[1] == "guardar":
        guardar_nota(sys.argv[2])
    elif len(sys.argv) >= 2 and sys.argv[1] == "contexto":
        contexto([])
    elif len(sys.argv) >= 3 and sys.argv[1] == "contexto_guardar":
        contexto(["guardar", sys.argv[2]])
    elif len(sys.argv) >= 2 and sys.argv[1] == "bitacora":
        bitacora(sys.argv[2:])
    elif len(sys.argv) >= 2 and sys.argv[1] == "rm":
        rm(sys.argv[2:])
    elif len(sys.argv) >= 2 and sys.argv[1] == "intento":
        intento(sys.argv[2:])
    elif len(sys.argv) >= 2 and sys.argv[1] == "ausencia":
        ausencia(sys.argv[2:])
    else:
        print(__doc__)
