#!/usr/bin/env python3
"""
consumo.py — Consumo de NEO por estado y descarga de la batería, medidos con un INA219

Lee el flujo del registrador (env consumo_logger, en un D1 Mini) que mezcla las
muestras del INA219 y la salida serie de NEO con un único reloj:

    I,<us>,<n>,<i_media_0.1mA>,<i_max_0.1mA>,<v_mV>   cada 10 ms
    N,<us>,<línea de NEO>

Las líneas de NEO marcan el estado (las [TIMING] y [WW] que ya imprime el
firmware), así que cada ventana de 10 ms se asigna a un estado y se integran
corriente, potencia y energía por estado. Protocolo: docs/experimento-consumo.md.

El INA219 va en el lado de la batería (TP4056 → INA219 → MT3608), así que la
corriente es la que sale de las celdas, con las pérdidas del elevador incluidas.
`--lado 5v` analiza los logs antiguos, medidos a la salida del elevador.

Comandos (desde firmware/):
    python tools/consumo.py grabar --port COM9 --sesion reposo_silencio
    python tools/consumo.py offset logs/consumo/<fecha>_offset.log
    python tools/consumo.py analizar logs/consumo/*.log --offset-ma 0.3 \\
        --capacidad-mah 7500 --salida ../docs/metrics/consumo_<fecha>
    python tools/consumo.py grabar --port COM9 --sesion descarga --cada-s 1
    python tools/consumo.py descarga logs/consumo/<fecha>_descarga.log --offset-ma 0.3 \\
        --estimacion-h 30 --salida ../docs/metrics/autonomia_<fecha>

"Pico" = máximo de muestras de 0,53 ms (el INA219 promedia cada conversión):
los transitorios de microsegundos no se ven.
"""

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

import analizar_log_wake as a

RAIZ = Path(__file__).resolve().parent.parent

# ── Estados ───────────────────────────────────────────────────────────────────
APAGADO, ARRANQUE, REPOSO, CAPTURA = "apagado", "arranque", "reposo", "captura_inferencia"
REPOSO_PROF = "reposo_profundo"
SALUDO, ESCUCHA, ENVIO, ESPERA, HABLANDO = "saludo", "escucha_activa", "envio", "espera_respuesta", "hablando"
DESCONOCIDO = "desconocido"
ORDEN = [ARRANQUE, REPOSO, REPOSO_PROF, CAPTURA, SALUDO, ESCUCHA, ENVIO, ESPERA, HABLANDO, APAGADO, DESCONOCIDO]
NOMBRE = {ARRANQUE: "Arranque (encendido → Listo)", REPOSO: "Reposo (pantalla apagada, VAD escuchando)",
          REPOSO_PROF: "Reposo profundo (sin WiFi, CPU a 80 MHz, VAD escuchando)",
          CAPTURA: "Captura + inferencia del wake word", SALUDO: "Saludo «¡Hola!» por el altavoz",
          ESCUCHA: "Escucha activa (espera de voz + grabación)", ENVIO: "Envío del audio por WiFi",
          ESPERA: "Espera de la respuesta", HABLANDO: "Hablando (TTS por el altavoz)",
          APAGADO: "Apagado (sin alimentación)", DESCONOCIDO: "Sin estado (antes de la primera marca)"}
AGREGADO = {REPOSO: "reposo", REPOSO_PROF: "reposo", CAPTURA: "reposo", ESCUCHA: "escucha activa",
            SALUDO: "conversación", ENVIO: "conversación", ESPERA: "conversación", HABLANDO: "conversación"}

# Marca de NEO → estado en el que entra (la primera que coincida)
MARCAS = [
    (a.RE_REPOSO, REPOSO),                                   # "vuelvo al reposo" (también sin servidor)
    (re.compile(r"\[NEO\] Listo"), REPOSO),
    (re.compile(r"rst:0x|ESP-ROM"), ARRANQUE),
    (re.compile(r"\[WW\] Captando"), CAPTURA),
    (re.compile(r"\[TIMING\] wake_detectado"), SALUDO),
    (a.RE_RES, REPOSO),                                      # inferencia sin wake: vuelve a escuchar
    (re.compile(r"entro en conversaci"), ESCUCHA),           # botón BOOT
    (re.compile(r"\[VAD\] Calibrando"), ESCUCHA),
    (re.compile(r"\[TIMING\] grabacion_fin"), ENVIO),
    (re.compile(r"\[TIMING\] envio_ws_fin"), ESPERA),
    (re.compile(r"\[TIMING\] playback_inicio"), HABLANDO),
    (re.compile(r"\[TIMING\] playback_fin"), ESCUCHA),
    # Redundantes: el amplificador de clase D puede corromper una línea del log justo al
    # empezar a sonar (visto el 24/10); estas marcas llegan unos ms después.
    (re.compile(r"\[NEO\] Reproduciendo:"), HABLANDO),
    (re.compile(r"\[NEO\] Reproducci.n completa"), ESCUCHA),
    # Red bajo demanda: la CPU baja a 80 MHz solo en reposo con la red apagada; vuelve
    # a 240 al captar, así que tras cada inferencia sin wake se reentra aquí.
    (re.compile(r"\[CPU\] 80 MHz"), REPOSO_PROF),
    (re.compile(r"\[NEO\] Frase [1-9]"), HABLANDO),           # aviso de error (la 0 es el saludo)
]
UMBRAL_APAGADO_MA = 2.0     # por debajo, NEO no está alimentado
R_SHUNT_OHM = 0.1           # el INA219 mide la tensión después del shunt: V_bat = V_bus + I·R
LADOS = {"bateria": ("batería (TP4056 → INA219 → entrada del MT3608), con las pérdidas del elevador",
                     "a la batería"),
         "5v": ("salida del elevador (5 V) → pin 5V de NEO", "a 5 V")}
# Cada arranque imprime una sola línea "rst:0x<motivo>"; 0xf es BROWN_OUT_RST en el S3.
RE_REINICIO = re.compile(r"rst:0x")
RE_BROWNOUT = re.compile(r"rst:0xf\b")
RE_DESPERTAR = re.compile(r"\[TIMING\] wake_detectado|Botón — entro en conversaci")
APAGADO_MIN_S = 0.3         # tiempo mínimo bajo el umbral para contar como apagado


def estado_de(texto):
    """Estado al que pasa NEO tras imprimir `texto`, o None si la línea no es una marca."""
    for patron, estado in MARCAS:
        if patron.search(texto):
            return estado
    return None


class Seguidor:
    """Sigue el estado de NEO en vivo y devuelve el resumen de cada estado al cerrarse.

    ventana() recibe cada muestra de 10 ms; evento() cada línea de NEO. Ambos devuelven la
    lista (vacía o con un elemento) de estados cerrados: estado, inicio, duración, corriente
    media y máxima, tensión mínima, energía y estado siguiente.
    shortcut: en vivo, la ventana de 10 ms del cambio puede contar en el estado que termina
    (llega antes que la línea de NEO); las cifras de referencia son las de `analizar`.
    """

    def __init__(self):
        self.estado, self.t0, self.bajo_desde = DESCONOCIDO, None, None
        self._reset()

    def _reset(self):
        self.n, self.si, self.sp, self.imax, self.vmin, self.t_ult = 0, 0.0, 0.0, 0.0, 99.0, None

    def _cambiar(self, nuevo, t):
        out = []
        if self.n and self.t0 is not None:
            dur = max(t - self.t0, 0.0)
            out.append({"estado": self.estado, "t_s": round(self.t0, 3), "duracion_s": round(dur, 3),
                        "i_media_ma": round(self.si / self.n, 1), "i_max_ma": round(self.imax, 1),
                        "v_min_v": round(self.vmin, 3), "energia_j": round(self.sp / self.n * dur / 1000, 3),
                        "siguiente": nuevo})
        self.estado, self.t0 = nuevo, t
        self._reset()
        return out

    def ventana(self, t, i, imax, v):
        out = []
        if self.t0 is None:
            self.t0 = t
        if i < UMBRAL_APAGADO_MA:
            self.bajo_desde = t if self.bajo_desde is None else self.bajo_desde
            if self.estado != APAGADO and t - self.bajo_desde >= APAGADO_MIN_S:
                out = self._cambiar(APAGADO, self.bajo_desde)
        else:
            self.bajo_desde = None
            if self.estado == APAGADO:
                out = self._cambiar(ARRANQUE, t)
        self.n += 1
        self.si += i
        self.sp += i * v
        self.imax = max(self.imax, imax)
        self.vmin = min(self.vmin, v)
        return out

    def evento(self, t, texto):
        nuevo = estado_de(texto)
        return self._cambiar(nuevo, t) if nuevo and nuevo != self.estado else []


def leer(lineas):
    """Parsea el flujo del registrador → (muestras dict de arrays, eventos [(t_s, texto)])."""
    t, n, i, imax, v, eventos = [], [], [], [], [], []
    for linea in lineas:
        partes = linea.rstrip("\r\n").split(",", 2)
        try:
            if partes[0] == "I":
                us, nn, im, ix, vm = linea.strip().split(",")[1:6]
                t.append(int(us) / 1e6); n.append(int(nn))
                i.append(int(im) / 10); imax.append(int(ix) / 10); v.append(int(vm) / 1000)
            elif partes[0] == "N" and len(partes) == 3:
                eventos.append((int(partes[1]) / 1e6, partes[2]))
        except ValueError:
            continue   # línea cortada o con ruido
    m = {"t": np.array(t), "n": np.array(n), "i": np.array(i), "imax": np.array(imax), "v": np.array(v)}
    return m, eventos


def estados_por_ventana(m, eventos):
    """Estado de cada ventana: el de la última marca de NEO, con apagado y arranque deducidos de la corriente."""
    t, i = m["t"], m["i"]
    if not len(t):
        return np.array([], dtype=object)
    ev = [(te, e) for te, txt in eventos if (e := estado_de(txt))]
    # Apagado: tramos de al menos APAGADO_MIN_S bajo el umbral; al volver la corriente empieza un arranque
    bajo = i < UMBRAL_APAGADO_MA
    k = 0
    while k < len(t):
        if bajo[k]:
            j = k
            while j < len(t) and bajo[j]:
                j += 1
            if t[min(j, len(t) - 1)] - t[k] >= APAGADO_MIN_S or j == len(t):
                ev.append((t[k], APAGADO))
                if j < len(t):
                    ev.append((t[j], ARRANQUE))
            k = j
        else:
            k += 1
    ev.sort(key=lambda x: x[0])
    tiempos = np.array([te for te, _ in ev])
    nombres = [e for _, e in ev]
    idx = np.searchsorted(tiempos, t, side="right") - 1
    return np.array([nombres[j] if j >= 0 else DESCONOCIDO for j in idx], dtype=object)


def duraciones(t):
    """Duración de cada ventana (hasta la siguiente); los huecos del registrador no cuentan."""
    if len(t) < 2:
        return np.full(len(t), 0.01)
    d = np.diff(t)
    tipico = float(np.median(d))
    d = np.where(d > 5 * tipico, tipico, d)   # hueco: el registrador no envió datos
    return np.append(d, tipico)


def tramos(estados):
    """[(estado, inicio, fin_exclusivo)] de ventanas consecutivas con el mismo estado."""
    out, k = [], 0
    while k < len(estados):
        j = k
        while j < len(estados) and estados[j] == estados[k]:
            j += 1
        out.append((estados[k], k, j))
        k = j
    return out


def estadisticas(m, sel, dt):
    """Corriente, potencia y energía de las ventanas `sel` (máscara o índices)."""
    i, v, imax, d = m["i"][sel], m["v"][sel], m["imax"][sel], dt[sel]
    if not len(i) or d.sum() == 0:
        return None
    seg = float(d.sum())
    p = v * i                                            # mW
    return {"tiempo_s": round(seg, 2),
            "i_media_ma": round(float((i * d).sum() / seg), 1),
            "i_p95_ma": round(float(np.percentile(i, 95)), 1),
            "i_max_ma": round(float(imax.max()), 1),
            "p_media_mw": round(float((p * d).sum() / seg), 0),
            "v_media_v": round(float((v * d).sum() / seg), 3),
            "v_min_v": round(float(v.min()), 3),
            "energia_j": round(float((p * d).sum() / 1000), 2),
            "carga_mah": round(float((i * d).sum() / 3600), 3)}


def analizar_sesion(m, eventos, offset_ma=0.0):
    m = dict(m, i=m["i"] - offset_ma, imax=m["imax"] - offset_ma)
    est = estados_por_ventana(m, eventos)
    dt = duraciones(m["t"])
    res = {"duracion_s": round(float(dt.sum()), 1), "ventanas": int(len(dt)), "estados": {}, "agregados": {},
           "interacciones": [], "arranques": []}
    for e in ORDEN:
        s = estadisticas(m, est == e, dt)
        if s:
            s["tramos"] = sum(1 for x, _, _ in tramos(est) if x == e)
            res["estados"][e] = s
    for ag in ("reposo", "escucha activa", "conversación"):
        s = estadisticas(m, np.array([AGREGADO.get(x) == ag for x in est]), dt)
        if s:
            res["agregados"][ag] = s
    tr = tramos(est)
    # Interacción: desde el saludo hasta el siguiente reposo/apagado
    for k, (e, ini, _) in enumerate(tr):
        if e != SALUDO:
            continue
        fin = next((f0 for x, f0, _ in tr[k + 1:] if x in (REPOSO, REPOSO_PROF, APAGADO, CAPTURA)), None)
        if fin is None:
            continue
        s = estadisticas(m, slice(ini, fin), dt)
        s["completa"] = any(x == HABLANDO for x, f0, _ in tr[k + 1:] if f0 < fin)
        s["t_inicio_s"] = round(float(m["t"][ini]), 2)
        res["interacciones"].append(s)
    for e, ini, fin in tr:
        if e == ARRANQUE:
            s = estadisticas(m, slice(ini, fin), dt)
            s["completo"] = fin < len(est) and est[fin] in (REPOSO, REPOSO_PROF)
            res["arranques"].append(s)
    return res, m, est, dt


def resumen_lista(vals):
    r = a.resumen(vals)
    return {k: v for k, v in r.items() if k in ("n", "media", "p50", "p90", "min", "max")}


def autonomia(p_reposo_mw, e_int_j, t_int_s, capacidad_mah, v_bateria, eficiencia):
    """Horas de batería con reposo y k interacciones/hora.

    Medido a 5 V: energía de la batería × eficiencia del elevador / potencia a 5 V. Medido en la
    batería se llama con eficiencia 1 y la tensión media medida: equivale a capacidad / corriente.
    """
    e_bat_mwh = capacidad_mah * v_bateria * eficiencia
    out = {}
    for k in (0, 10, 30):
        p = p_reposo_mw + (k * (e_int_j * 1000 - p_reposo_mw * t_int_s) / 3600 if k else 0)
        out[f"{k}_interacciones_h"] = {"p_media_mw": round(p, 0), "horas": round(e_bat_mwh / p, 1)}
    return out


class Agregador:
    """Junta las líneas I de 10 ms en una cada `cada_s` segundos (descargas de muchas horas).

    Corriente y tensión: media de las ventanas; máximo: el mayor. Mismo formato que el
    registrador, así que `analizar` y `descarga` leen los dos logs igual.
    """

    def __init__(self, cada_s):
        self.cada_s, self.t0, self.k = cada_s, None, []

    def linea(self, us, n, i, imax, v):
        """Añade una ventana; devuelve la línea agregada cuando se cierra el bloque, o None."""
        out = None
        if self.t0 is not None and us - self.t0 >= self.cada_s * 1e6:
            out = self.cerrar()
        if self.t0 is None:
            self.t0 = us
        self.k.append((n, i, imax, v))
        return out

    def cerrar(self):
        if not self.k:
            return None
        x = np.array(self.k)
        out = f"I,{self.t0},{int(x[:, 0].sum())},{round(x[:, 1].mean())},{int(x[:, 2].max())},{round(x[:, 3].mean())}\n"
        self.t0, self.k = None, []
        return out


# ── Comandos ──────────────────────────────────────────────────────────────────

def cmd_grabar(args):
    import serial
    ruta = RAIZ / "logs" / "consumo" / f"{datetime.now():%Y%m%d_%H%M%S}_{args.sesion}.log"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = args.port, args.baud, 0.2
    s.dtr = s.rts = False
    s.open()
    ruta_estados = ruta.with_suffix(".estados.csv")
    print(f"Grabando en {ruta}\nCambios de estado en {ruta_estados}\nCtrl+C para terminar.\n")
    print(f"  {'hora':<8}  {'estado que termina':<19}{'dura':>8}  {'I media':>9}  {'I máx':>8}  "
          f"{'V mín':>6}  {'energía':>8}   → siguiente")
    seg = Seguidor()
    agr = Agregador(args.cada_s) if args.cada_s else None
    ult, acum, ventanas, errores = time.time(), [], 0, 0

    def mostrar(cerrados, fe):
        for r in cerrados:
            fe.write(",".join(str(r[k]) for k in r) + "\n")
            fe.flush()
            print(f"\r  {datetime.now():%H:%M:%S}  {r['estado']:<19}{r['duracion_s']:7.2f}s  "
                  f"{r['i_media_ma']:6.1f} mA  {r['i_max_ma']:5.0f} mA  {r['v_min_v']:5.2f}V  "
                  f"{r['energia_j']:7.2f} J   → {r['siguiente']}" + " " * 12)

    try:
        with open(ruta, "w", encoding="utf-8") as f, open(ruta_estados, "w", encoding="utf-8") as fe:
            fe.write("t_s,estado,duracion_s,i_media_ma,i_max_ma,v_min_v,energia_j,siguiente\n")
            while True:
                linea = s.readline().decode("utf-8", "replace")
                if linea:
                    if not (agr and linea.startswith("I,")):
                        f.write(linea if linea.endswith("\n") else linea + "\n")
                    p = linea.strip().split(",", 2)
                    try:
                        if p[0] == "I" and len(p) == 3:
                            campos = linea.strip().split(",")
                            if agr and (junta := agr.linea(*(int(x) for x in campos[1:6]))):
                                f.write(junta)
                            t, i, ix, v = (int(campos[1]) / 1e6, int(campos[3]) / 10,
                                           int(campos[4]) / 10, int(campos[5]) / 1000)
                            acum.append((i, ix, v))
                            ventanas += 1
                            mostrar(seg.ventana(t, i, ix, v), fe)
                        elif p[0] == "N" and len(p) == 3:
                            mostrar(seg.evento(int(p[1]) / 1e6, p[2]), fe)
                        elif p[0] in ("ERROR", "INFO"):
                            errores += p[0] == "ERROR"
                            if "I2C fallidas" not in linea:   # suelen venir en ráfagas: solo se cuentan
                                print(f"\r  {linea.strip()}" + " " * 40)
                    except (ValueError, IndexError):
                        pass   # línea cortada o con ruido
                if time.time() - ult >= 1.0:
                    if acum:
                        x = np.array(acum)
                        print(f"\r  ahora: {seg.estado:<19} I {x[:, 0].mean():6.1f} mA (máx {x[:, 1].max():6.1f})  "
                              f"V {x[:, 2].mean():5.2f}  ventanas/s {ventanas:3d}  errores {errores}   ",
                              end="", flush=True)
                    else:
                        print("\r  sin datos del registrador…   ", end="", flush=True)
                    ult, acum, ventanas = time.time(), [], 0
    except KeyboardInterrupt:
        if agr and (junta := agr.cerrar()):
            with open(ruta, "a", encoding="utf-8") as f:
                f.write(junta)
        print(f"\nGuardado: {ruta}\n          {ruta_estados}")
    finally:
        s.close()


def cmd_offset(args):
    m, eventos = leer(open(args.log, encoding="utf-8", errors="replace"))
    if not len(m["i"]):
        sys.exit("El log no tiene muestras I.")
    if eventos:
        print(f"Aviso: el log tiene {len(eventos)} líneas de NEO; el offset debe medirse con NEO desconectado.")
    print(f"Offset: {m['i'].mean():.2f} mA (desv. {m['i'].std():.2f} mA, {len(m['i'])} ventanas). "
          f"Pásalo a analizar con --offset-ma {m['i'].mean():.2f}")


def cmd_analizar(args):
    sesiones, global_m, global_e = [], [], []
    for ruta in args.logs:
        m, eventos = leer(open(ruta, encoding="utf-8", errors="replace"))
        if not len(m["t"]):
            print(f"Aviso: {ruta} no tiene muestras; se omite.")
            continue
        res, m2, est, dt = analizar_sesion(m, eventos, args.offset_ma)
        res["log"] = Path(ruta).name
        sesiones.append(res)
        global_m.append((m2, est, dt))
    if not sesiones:
        sys.exit("Sin datos.")

    # Totales: se concatenan las ventanas de todas las sesiones
    cat = lambda k: np.concatenate([x[0][k] for x in global_m])
    m_all = {k: cat(k) for k in ("t", "i", "imax", "v")}
    est_all = np.concatenate([x[1] for x in global_m])
    dt_all = np.concatenate([x[2] for x in global_m])
    total = {"estados": {}, "agregados": {}}
    for e in ORDEN:
        s = estadisticas(m_all, est_all == e, dt_all)
        if s:
            s["tramos"] = sum(r["estados"].get(e, {}).get("tramos", 0) for r in sesiones)
            total["estados"][e] = s
    for ag in ("reposo", "escucha activa", "conversación"):
        s = estadisticas(m_all, np.array([AGREGADO.get(x) == ag for x in est_all]), dt_all)
        if s:
            total["agregados"][ag] = s
    inter = [x for r in sesiones for x in r["interacciones"] if x["completa"]]
    arr = [x for r in sesiones for x in r["arranques"] if x["completo"]]
    total["interacciones"] = {k: resumen_lista([x[c] for x in inter]) for k, c in
                              (("duracion_s", "tiempo_s"), ("energia_j", "energia_j"),
                               ("carga_mah", "carga_mah"), ("i_media_ma", "i_media_ma"))} if inter else None
    total["arranque"] = {k: resumen_lista([x[c] for x in arr]) for k, c in
                         (("duracion_s", "tiempo_s"), ("pico_ma", "i_max_ma"), ("energia_j", "energia_j"))} if arr else None
    rep = total["agregados"].get("reposo")
    # En la batería ya se mide lo que sale de las celdas: sin eficiencia supuesta, con su tensión medida.
    en_bateria = args.lado == "bateria"
    v_bat = rep["v_media_v"] if en_bateria and rep else args.v_bateria
    eficiencia = 1.0 if en_bateria else args.eficiencia
    total["autonomia_estimada"] = autonomia(rep["p_media_mw"], total["interacciones"]["energia_j"]["media"],
                                            total["interacciones"]["duracion_s"]["media"], args.capacidad_mah,
                                            v_bat, eficiencia) \
        if rep and inter and args.capacidad_mah else None
    res = {"fecha": f"{datetime.now():%Y-%m-%d %H:%M}", "offset_ma": args.offset_ma, "lado": args.lado,
           "capacidad_mah": args.capacidad_mah, "v_bateria": round(v_bat, 3),
           "eficiencia_supuesta": None if en_bateria else eficiencia,
           "punto_de_medida": LADOS[args.lado][0],
           "instrumento": "INA219, shunt 0,1 Ω, 12 bit (532 µs), ~1 kHz, ventanas de 10 ms",
           "total": total, "sesiones": sesiones}

    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "consumo.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    texto = informe(res)
    (salida / "informe.md").write_text(texto, encoding="utf-8")
    traza = trazar(global_m, salida / "traza_interaccion.png", LADOS[args.lado][1])
    print(texto)
    print(f"\nEscrito en {salida}: consumo.json, informe.md" + (", traza_interaccion.png" if traza else ""))


def informe(res):
    tot = res["total"]
    donde = LADOS[res.get("lado", "5v")][1]
    L = [f"# Consumo de NEO por estado — {res['fecha']}", "",
         f"Punto de medida: {res['punto_de_medida']}. Instrumento: {res['instrumento']}. "
         f"Offset restado: {res['offset_ma']} mA. Pico = máximo de muestras de 0,53 ms.", "",
         "## Por estado", "",
         "| Estado | Agregado | Tramos | Tiempo (s) | I media (mA) | I p95 (mA) | I máx (mA) | P media (mW) | V media | V mín |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for e in ORDEN:
        s = tot["estados"].get(e)
        if s and e not in (APAGADO, DESCONOCIDO):
            L.append(f"| {NOMBRE[e]} | {AGREGADO.get(e, '—')} | {s['tramos']} | {s['tiempo_s']} | **{s['i_media_ma']}** | "
                     f"{s['i_p95_ma']} | {s['i_max_ma']} | {s['p_media_mw']:.0f} | {s['v_media_v']} | {s['v_min_v']} |")
    L += ["", "## Agregados del ROADMAP (1.4)", "",
          "| Estado | Tiempo (s) | I media (mA) | I máx (mA) | P media (mW) |", "|---|---|---|---|---|"]
    for ag, s in tot["agregados"].items():
        L.append(f"| {ag} | {s['tiempo_s']} | **{s['i_media_ma']}** | {s['i_max_ma']} | {s['p_media_mw']:.0f} |")
    L += ["", "## Por sesión", "", "| Log | Duración (s) | I media reposo (mA) | I media total (mA) | Interacciones | Arranques |",
          "|---|---|---|---|---|---|"]
    for r in res["sesiones"]:
        rep = r["agregados"].get("reposo", {}).get("i_media_ma", "—")
        todo = [s for e, s in r["estados"].items() if e not in (APAGADO, DESCONOCIDO)]
        i_tot = round(sum(s["i_media_ma"] * s["tiempo_s"] for s in todo) / max(sum(s["tiempo_s"] for s in todo), 1e-9), 1)
        L.append(f"| {r['log']} | {r['duracion_s']} | {rep} | {i_tot} | "
                 f"{sum(x['completa'] for x in r['interacciones'])} | {sum(x['completo'] for x in r['arranques'])} |")
    if tot["interacciones"]:
        it = tot["interacciones"]
        L += ["", f"## Interacción completa (n = {it['duracion_s']['n']}, desde el saludo hasta volver al reposo)", "",
              "| Métrica | Media | Mediana | Mín | Máx |", "|---|---|---|---|---|"]
        for k, nom in (("duracion_s", "Duración (s)"), ("energia_j", f"Energía {donde} (J)"),
                       ("carga_mah", f"Carga {donde} (mAh)"), ("i_media_ma", "I media (mA)")):
            r = it[k]
            L.append(f"| {nom} | {r['media']} | {r['p50']} | {r['min']} | {r['max']} |")
    if tot["arranque"]:
        ar = tot["arranque"]
        L += ["", f"## Arranque (n = {ar['duracion_s']['n']}, encendido → `[NEO] Listo`)", "",
              f"Duración {ar['duracion_s']['p50']} s (mediana), pico {ar['pico_ma']['max']} mA (máximo), "
              f"energía {ar['energia_j']['p50']} J (mediana)."]
    if tot["autonomia_estimada"]:
        if res["eficiencia_supuesta"] is None:
            L += ["", f"## Autonomía estimada ({res['capacidad_mah']} mAh, tensión media medida {res['v_bateria']} V)", ""]
        else:
            L += ["", f"## Autonomía estimada ({res['capacidad_mah']} mAh × {res['v_bateria']} V, "
                  f"eficiencia del elevador {res['eficiencia_supuesta']} supuesta)", ""]
        L += [f"| Uso | P media {donde} (mW) | Horas |", "|---|---|---|"]
        for k, r in tot["autonomia_estimada"].items():
            L.append(f"| reposo + {k.split('_')[0]} interacciones/h | {r['p_media_mw']:.0f} | **{r['horas']}** |")
        L.append("\nEstimación a partir de las sesiones cortas; la valida la descarga completa (2.3, `consumo.py descarga`).")
    return "\n".join(L) + "\n"


COLORES = {ARRANQUE: "#999999", REPOSO: "#cfe8cf", REPOSO_PROF: "#e6f4e6", CAPTURA: "#8fd18f", SALUDO: "#ffd27f", ESCUCHA: "#9ec5fe",
           ENVIO: "#c29ffa", ESPERA: "#e0c3fc", HABLANDO: "#ff9f80", APAGADO: "#ffffff", DESCONOCIDO: "#ffffff"}


def trazar(global_m, ruta, donde="a la batería"):
    """Traza de la primera interacción completa, con el fondo coloreado por estado."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for m, est, _ in global_m:
        tr = tramos(est)
        for k, (e, ini, _) in enumerate(tr):
            if e != SALUDO:
                continue
            fin = next((f0 for x, f0, _ in tr[k + 1:] if x in (REPOSO, REPOSO_PROF, APAGADO, CAPTURA)), None)
            if fin is None or not any(x == HABLANDO for x, f0, _ in tr[k + 1:] if f0 < fin):
                continue
            t0 = m["t"][ini]
            sel = (m["t"] >= t0 - 3) & (m["t"] <= m["t"][fin - 1] + 3)
            t = m["t"][sel] - t0
            fig, ax = plt.subplots(figsize=(11, 4))
            for e2, a0, a1 in tramos(est[sel]):
                ax.axvspan(t[a0], t[min(a1, len(t) - 1)], color=COLORES[e2], alpha=0.6, lw=0,
                           label=NOMBRE[e2].split(" (")[0])
            ax.plot(t, m["imax"][sel], color="#555", lw=0.5, alpha=0.5, label="máximo (0,53 ms)")
            ax.plot(t, m["i"][sel], color="black", lw=1, label="media de 10 ms")
            h, l = ax.get_legend_handles_labels()
            unico = dict(zip(l, h))
            ax.legend(unico.values(), unico.keys(), fontsize=7, loc="upper left", ncol=3)
            ax.set_xlabel("s desde el wake word"); ax.set_ylabel(f"mA {donde}")
            ax.set_title("NEO: corriente durante una interacción completa")
            fig.tight_layout(); fig.savefig(ruta, dpi=130); plt.close(fig)
            return True
    return False


def resumen_sesion(m, offset_ma=0.0, desde_s=0.0):
    """Estadísticas de toda la sesión con NEO alimentado, sin estados (sesiones sin log de NEO).
    `desde_s` descarta el principio: una sesión de reposo que no empezó ya en reposo profundo."""
    m = dict(m, i=m["i"] - offset_ma, imax=m["imax"] - offset_ma)
    vivo = (m["i"] >= UMBRAL_APAGADO_MA) & (m["t"] - m["t"][0] >= desde_s)
    return estadisticas(m, vivo, duraciones(m["t"])) if vivo.any() else None


def analizar_sesiones(reposo, conversacion, interacciones, capacidad_mah=None):
    """Reposo (sesiones enteras en reposo) y coste extra por interacción de una sesión con N.

    Sin el log de NEO no se separan los estados: el reposo es la media de sesiones en las que
    NEO solo escucha, y cada interacción cuesta lo que la sesión de conversación consume por
    encima de ese reposo, repartido entre las N interacciones contadas a mano.
    """
    def juntar(lista):
        seg = sum(r["tiempo_s"] for r in lista)
        pond = lambda k: sum(r[k] * r["tiempo_s"] for r in lista) / seg
        return {"tiempo_s": round(seg, 1), "i_media_ma": round(pond("i_media_ma"), 1),
                "p_media_mw": round(pond("p_media_mw"), 0), "v_media_v": round(pond("v_media_v"), 3),
                "i_max_ma": max(r["i_max_ma"] for r in lista), "v_min_v": min(r["v_min_v"] for r in lista)}

    res = {"reposo": juntar(reposo) if reposo else None, "conversacion": None, "autonomia_estimada": None}
    rep = res["reposo"]
    if conversacion and rep and interacciones:
        c = juntar(conversacion)
        extra_j = (c["p_media_mw"] - rep["p_media_mw"]) * c["tiempo_s"] / 1000 / interacciones
        extra_mah = (c["i_media_ma"] - rep["i_media_ma"]) * c["tiempo_s"] / 3600 / interacciones
        res["conversacion"] = dict(c, interacciones=interacciones, extra_por_interaccion_j=round(extra_j, 2),
                                   extra_por_interaccion_mah=round(extra_mah, 3))
        if capacidad_mah:
            # t_int = 0: el coste por interacción ya es solo lo que pasa del reposo
            res["autonomia_estimada"] = autonomia(rep["p_media_mw"], extra_j, 0, capacidad_mah, rep["v_media_v"], 1.0)
    elif rep and capacidad_mah:
        res["autonomia_estimada"] = autonomia(rep["p_media_mw"], 0, 0, capacidad_mah, rep["v_media_v"], 1.0)
        res["autonomia_estimada"] = {"0_interacciones_h": res["autonomia_estimada"]["0_interacciones_h"]}
    return res


def cmd_sesiones(args):
    def leer_todas(rutas, desde=()):
        out = []
        for k, ruta in enumerate(rutas or []):
            d = desde[k] if k < len(desde) else 0.0
            r = resumen_sesion(leer(open(ruta, encoding="utf-8", errors="replace"))[0], args.offset_ma, d)
            if r:
                out.append(dict(r, log=Path(ruta).name, desde_s=d))
            else:
                print(f"Aviso: {ruta} no tiene muestras con NEO alimentado; se omite.")
        return out
    reposo, conv = leer_todas(args.reposo, args.reposo_desde_s or ()), leer_todas(args.conversacion)
    res = analizar_sesiones(reposo, conv, args.interacciones, args.capacidad_mah)
    res.update({"fecha": f"{datetime.now():%Y-%m-%d %H:%M}", "offset_ma": args.offset_ma,
                "punto_de_medida": LADOS["bateria"][0], "capacidad_mah": args.capacidad_mah,
                "sesiones": {"reposo": reposo, "conversacion": conv}})
    L = [f"# Consumo de NEO desde la batería, por sesiones — {res['fecha']}", "",
         f"Punto de medida: {res['punto_de_medida']}. Offset restado: {args.offset_ma} mA. "
         "Sin el log de NEO: cada sesión se mide entera (ver docs/experimento-consumo.md).", "",
         "| Sesión | Tiempo (s) | I media (mA) | I p95 (mA) | I máx (mA) | P media (mW) | V media | V mín |",
         "|---|---|---|---|---|---|---|---|"]
    for tipo in ("reposo", "conversacion"):
        for r in res["sesiones"][tipo]:
            L.append(f"| {r['log']} | {r['tiempo_s']} | **{r['i_media_ma']}** | {r['i_p95_ma']} | {r['i_max_ma']} | "
                     f"{r['p_media_mw']:.0f} | {r['v_media_v']} | {r['v_min_v']} |")
    if res["reposo"]:
        r = res["reposo"]
        L += ["", f"**Reposo:** {r['i_media_ma']} mA, {r['p_media_mw']:.0f} mW a {r['v_media_v']} V "
                  f"({r['tiempo_s']} s en total)."]
    if res["conversacion"]:
        c = res["conversacion"]
        L.append(f"**Conversación:** {c['i_media_ma']} mA de media en {c['tiempo_s']} s con {c['interacciones']} "
                 f"interacciones; cada una cuesta {c['extra_por_interaccion_j']} J "
                 f"({c['extra_por_interaccion_mah']} mAh) por encima del reposo.")
    if res["autonomia_estimada"]:
        L += ["", f"## Autonomía estimada ({args.capacidad_mah} mAh)", "", "| Uso | P media (mW) | Horas |", "|---|---|---|"]
        for k, r in res["autonomia_estimada"].items():
            L.append(f"| reposo + {k.split('_')[0]} interacciones/h | {r['p_media_mw']:.0f} | **{r['horas']}** |")
    texto = "\n".join(L) + "\n"
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "sesiones.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    (salida / "informe_sesiones.md").write_text(texto, encoding="utf-8")
    print(texto)
    print(f"Escrito en {salida}: sesiones.json, informe_sesiones.md")


def analizar_descarga(m, eventos, offset_ma=0.0, bloque_s=60):
    """Descarga completa (2.3): duración hasta el corte, carga y energía entregadas, reinicios.

    El corte es la última ventana con NEO alimentado: la protección del TP4056 desconecta las
    celdas. La tensión de la batería se reconstruye sumando la caída en el shunt.
    """
    t, i = m["t"], m["i"] - offset_ma
    vivo = np.flatnonzero(i >= UMBRAL_APAGADO_MA)
    if not len(vivo):
        return None
    v_bat = m["v"] + i / 1000 * R_SHUNT_OHM
    dt = duraciones(t)
    ini, fin = vivo[0], vivo[-1] + 1
    t0, t_fin = t[ini], t[fin - 1]
    sel = slice(ini, fin)
    i_s, v_s, d_s = np.clip(i[sel], 0, None), v_bat[sel], dt[sel]
    carga_mah = float((i_s * d_s).sum() / 3600)
    energia_wh = float((i_s * v_s * d_s).sum() / 3.6e6)
    horas = lambda x: round(float((x - t0) / 3600), 3)
    dentro = lambda patron: [te for te, txt in eventos if patron.search(txt) and t0 <= te <= t_fin]
    reinicios, brownouts = dentro(RE_REINICIO), dentro(RE_BROWNOUT)
    # Curva por bloques: media de la tensión de la batería y de la corriente
    b = ((t[sel] - t0) // bloque_s).astype(int)
    curva = []
    for k in np.unique(b):
        s = b == k
        curva.append({"h": round(float(k * bloque_s / 3600), 4), "v_bat_v": round(float(v_s[s].mean()), 3),
                      "v_bat_min_v": round(float(v_s[s].min()), 3), "i_ma": round(float(i_s[s].mean()), 1)})
    return {"duracion_h": horas(t_fin + dt[fin - 1]),
            "carga_mah": round(carga_mah, 1), "energia_wh": round(energia_wh, 3),
            "i_media_ma": round(carga_mah * 3600 / max(float(d_s.sum()), 1e-9), 1),
            "v_bat_inicio_v": curva[0]["v_bat_v"], "v_bat_fin_v": curva[-1]["v_bat_v"],
            "v_bat_min_v": round(float(v_s.min()), 3),
            "reinicios": len(reinicios), "reinicios_h": [horas(x) for x in reinicios],
            "brownouts": len(brownouts), "brownouts_h": [horas(x) for x in brownouts],
            "interacciones": len(dentro(RE_DESPERTAR)),
            "corte_detectado": bool(fin < len(t)),
            "curva": curva}


def cmd_descarga(args):
    m, eventos = leer(open(args.log, encoding="utf-8", errors="replace"))
    r = analizar_descarga(m, eventos, args.offset_ma)
    if not r:
        sys.exit("El log no tiene muestras con NEO alimentado.")
    r.update({"log": Path(args.log).name, "offset_ma": args.offset_ma, "estimacion_h": args.estimacion_h,
              "capacidad_mah": args.capacidad_mah, "punto_de_medida": LADOS["bateria"][0]})
    if args.estimacion_h:
        r["error_estimacion_pct"] = round((args.estimacion_h - r["duracion_h"]) / r["duracion_h"] * 100, 1)
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "descarga.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    pct = f" ({r['carga_mah'] / args.capacidad_mah * 100:.0f} % de {args.capacidad_mah:.0f} mAh)" if args.capacidad_mah else ""
    L = [f"# Autonomía real de NEO — descarga completa ({r['log']})", "",
         f"Punto de medida: {r['punto_de_medida']}. Offset restado: {r['offset_ma']} mA. "
         f"Tensión de la batería = tensión del bus + caída en el shunt de {R_SHUNT_OHM} Ω.", "",
         "| Métrica | Valor |", "|---|---|",
         f"| **Autonomía (hasta el corte)** | **{r['duracion_h']} h** |",
         f"| Corte por la protección detectado | {'sí' if r['corte_detectado'] else 'no: el log termina con NEO encendido'} |",
         f"| Carga entregada | {r['carga_mah']} mAh{pct} |",
         f"| Energía entregada | {r['energia_wh']} Wh |",
         f"| Corriente media | {r['i_media_ma']} mA |",
         f"| Tensión de la batería: inicio → fin (mín.) | {r['v_bat_inicio_v']} → {r['v_bat_fin_v']} V ({r['v_bat_min_v']} V) |",
         f"| Interacciones durante la prueba | {r['interacciones']} |",
         f"| Reinicios (de ellos, brownout) | {r['reinicios']} ({r['brownouts']}) |"]
    if r["brownouts"]:
        L.append(f"| Primer brownout | {r['brownouts_h'][0]} h |")
    if args.estimacion_h:
        L.append(f"| Estimación de 1.4 frente a la real | {args.estimacion_h} h ({r['error_estimacion_pct']:+} %) |")
    texto = "\n".join(L) + "\n"
    (salida / "informe.md").write_text(texto, encoding="utf-8")
    trazar_descarga(r, salida / "descarga.png")
    print(texto)
    print(f"Escrito en {salida}: descarga.json, informe.md, descarga.png")


def trazar_descarga(r, ruta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    h = [x["h"] for x in r["curva"]]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    a1.plot(h, [x["v_bat_v"] for x in r["curva"]], color="black", lw=1, label="media")
    a1.plot(h, [x["v_bat_min_v"] for x in r["curva"]], color="#888", lw=0.5, label="mínimo")
    for k, x in enumerate(r["brownouts_h"]):
        a1.axvline(x, color="red", lw=0.8, ls="--", label="brownout" if k == 0 else None)
    a1.set_ylabel("V de la batería"); a1.legend(fontsize=8); a1.grid(alpha=0.3)
    a2.plot(h, [x["i_ma"] for x in r["curva"]], color="#1f5fbf", lw=1)
    a2.set_ylabel("mA (media por bloque)"); a2.set_xlabel("horas"); a2.grid(alpha=0.3)
    a1.set_title(f"NEO: descarga completa — {r['duracion_h']} h, {r['carga_mah']} mAh")
    fig.tight_layout(); fig.savefig(ruta, dpi=130); plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grabar", help="guardar el flujo del registrador")
    g.add_argument("--port", required=True)
    g.add_argument("--baud", type=int, default=921600)
    g.add_argument("--sesion", required=True, help="arranque, reposo_silencio, reposo_ruido, conversacion, offset, descarga…")
    g.add_argument("--cada-s", type=float, default=0, help="juntar las muestras en una línea cada N s (descargas largas)")
    o = sub.add_parser("offset", help="cero del INA219 en vacío (NEO desconectado)")
    o.add_argument("log")
    an = sub.add_parser("analizar", help="estados, energía, interacciones y autonomía")
    an.add_argument("logs", nargs="+")
    an.add_argument("--offset-ma", type=float, default=0.0)
    an.add_argument("--capacidad-mah", type=float, default=None, help="capacidad del pack (3 celdas en paralelo)")
    an.add_argument("--lado", choices=list(LADOS), default="bateria", help="dónde está el INA219")
    an.add_argument("--v-bateria", type=float, default=3.7, help="tensión nominal de la celda (solo --lado 5v)")
    an.add_argument("--eficiencia", type=float, default=0.85, help="eficiencia del elevador, supuesta (solo --lado 5v)")
    an.add_argument("--salida", default=str(RAIZ.parent / "docs" / "metrics" / f"consumo_{datetime.now():%Y%m%d}"))
    d = sub.add_parser("descarga", help="autonomía real: descarga completa hasta el corte (2.3)")
    d.add_argument("log")
    d.add_argument("--offset-ma", type=float, default=0.0)
    d.add_argument("--capacidad-mah", type=float, default=None, help="capacidad del pack, para el %% entregado")
    d.add_argument("--estimacion-h", type=float, default=None, help="autonomía estimada por `analizar`, para comparar")
    d.add_argument("--salida", default=str(RAIZ.parent / "docs" / "metrics" / f"autonomia_{datetime.now():%Y%m%d}"))
    se = sub.add_parser("sesiones", help="consumo por sesiones enteras, sin el log de NEO")
    se.add_argument("--reposo", nargs="+", help="sesiones en las que NEO solo escucha")
    se.add_argument("--reposo-desde-s", nargs="+", type=float,
                    help="segundos descartados al principio de cada sesión de reposo, en el mismo orden "
                         "(la que no empezó en reposo profundo)")
    se.add_argument("--conversacion", nargs="+", help="sesiones con N interacciones contadas a mano")
    se.add_argument("--interacciones", type=int, help="interacciones completas en las sesiones de conversación")
    se.add_argument("--offset-ma", type=float, default=0.0)
    se.add_argument("--capacidad-mah", type=float, default=None, help="capacidad del pack (3 celdas en paralelo)")
    se.add_argument("--salida", default=str(RAIZ.parent / "docs" / "metrics" / f"consumo_{datetime.now():%Y%m%d}"))
    args = p.parse_args()
    {"grabar": cmd_grabar, "offset": cmd_offset, "analizar": cmd_analizar, "descarga": cmd_descarga,
     "sesiones": cmd_sesiones}[args.cmd](args)


if __name__ == "__main__":
    main()
