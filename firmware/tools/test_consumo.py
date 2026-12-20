"""Prueba de consumo.py sin hardware: log sintético del registrador con estados conocidos.

    python -m pytest tools/test_consumo.py
"""

import consumo as c


def log_sintetico():
    """Apagado 1 s → arranque 2 s → reposo 3 s → una interacción completa → reposo 2 s.

    Corriente constante por estado (mA): arranque 200, reposo 100, saludo 300,
    escucha 150, envío 250, espera 120, hablando 400. Tensión 5,000 V. Ventanas de 10 ms.
    """
    tramos = [(1.0, 0), (2.0, 200), (3.0, 100), (1.0, 300), (2.0, 150), (0.5, 250),
              (2.0, 120), (3.0, 400), (2.0, 150), (2.0, 100)]
    marcas = {1.05: "ESP-ROM:esp32s3-20210327", 3.0: "[NEO] Listo — toca BOOT",
              5.5: "[WW] Captando: rms=200  noise=20", 5.9: "[WW] Resultado: clase=0 (hola_neo)  score=0.996  cmd=1",
              6.0: "[TIMING] wake_detectado 6000", 7.0: "[VAD] Calibrando ruido de fondo...",
              9.0: "[TIMING] grabacion_fin 9000", 9.5: "[TIMING] envio_ws_fin 9500",
              11.5: "[TIMING] playback_inicio 11500", 14.5: "[TIMING] playback_fin 14500",
              16.5: "[NEO] Silencio prolongado — vuelvo al reposo (di 'Hola NEO')"}
    lineas, t = [], 0.0
    for dur, ma in tramos:
        for _ in range(round(dur / 0.01)):
            ma_ = 100 if 5.5 <= t < 5.9 else ma          # captura: misma corriente que el reposo
            lineas.append((t, f"I,{round(t * 1e6)},10,{ma_ * 10},{ma_ * 10 + 50},5000"))
            t = round(t + 0.01, 6)
    lineas += [(tt, f"N,{round(tt * 1e6)},{txt}") for tt, txt in marcas.items()]
    return [l for _, l in sorted(lineas)]


def test_estados_y_corrientes():
    m, ev = c.leer(log_sintetico())
    res, m2, est, dt = c.analizar_sesion(m, ev)
    e = res["estados"]
    assert set(e) == {c.APAGADO, c.ARRANQUE, c.REPOSO, c.CAPTURA, c.SALUDO, c.ESCUCHA, c.ENVIO, c.ESPERA, c.HABLANDO}
    esperado = {c.ARRANQUE: 200, c.REPOSO: 100, c.CAPTURA: 100, c.SALUDO: 300, c.ESCUCHA: 150,
                c.ENVIO: 250, c.ESPERA: 120, c.HABLANDO: 400}
    for est_, ma in esperado.items():
        assert e[est_]["i_media_ma"] == ma, est_
        assert e[est_]["i_max_ma"] == ma + 5
    assert abs(e[c.HABLANDO]["tiempo_s"] - 3.0) < 0.02
    assert abs(e[c.ESCUCHA]["tiempo_s"] - 4.0) < 0.02          # 2 s antes de grabar + 2 s tras hablar
    assert e[c.HABLANDO]["p_media_mw"] == 2000                  # 400 mA × 5 V


def test_energia_cuadra():
    m, ev = c.leer(log_sintetico())
    res, *_ = c.analizar_sesion(m, ev)
    total = sum(s["energia_j"] for s in res["estados"].values())
    integral = sum(int(l.split(",")[3]) / 10 * 5.0 * 0.01 for l in log_sintetico() if l.startswith("I")) / 1000
    assert abs(total - integral) / integral < 0.01


def test_interaccion_y_arranque():
    m, ev = c.leer(log_sintetico())
    res, *_ = c.analizar_sesion(m, ev)
    (it,) = res["interacciones"]
    assert it["completa"] and abs(it["tiempo_s"] - 10.5) < 0.02  # saludo 6.0 → reposo 16.5
    (ar,) = res["arranques"]
    assert ar["completo"] and abs(ar["tiempo_s"] - 2.0) < 0.02 and ar["i_max_ma"] == 205
    assert res["agregados"]["conversación"]["tiempo_s"] > 0 and "escucha activa" in res["agregados"]


def test_offset_y_lineas_corruptas():
    lineas = log_sintetico() + ["I,123,basura", "N,xx,linea rota", "\x00\x7f"]
    m, ev = c.leer(lineas)
    res, *_ = c.analizar_sesion(m, ev, offset_ma=10)
    assert res["estados"][c.REPOSO]["i_media_ma"] == 90


def test_marca_redundante_si_se_corrompe_playback_inicio():
    # El amplificador puede corromper "[TIMING] playback_inicio"; "[NEO] Reproduciendo" la sustituye
    lineas = [l.replace("[TIMING] playback_inicio 11500", "����") for l in log_sintetico()]
    lineas.append("N,11510000,[NEO] Reproduciendo: 96000 bytes (3.00s)")
    m, ev = c.leer(sorted(lineas, key=lambda l: int(l.split(",")[1]) if l[0] in "IN" else 0))
    res, *_ = c.analizar_sesion(m, ev)
    assert abs(res["estados"][c.HABLANDO]["tiempo_s"] - 2.99) < 0.02
    assert res["estados"][c.HABLANDO]["i_media_ma"] == 400


def test_seguidor_en_vivo_coincide_con_el_analisis():
    """Las transiciones que imprime `grabar` (Seguidor) cuadran con el análisis por lotes."""
    seg, cerrados = c.Seguidor(), []
    for l in log_sintetico():
        p = l.split(",", 2)
        if p[0] == "I":
            x = l.split(",")
            cerrados += seg.ventana(int(x[1]) / 1e6, int(x[3]) / 10, int(x[4]) / 10, int(x[5]) / 1000)
        else:
            cerrados += seg.evento(int(p[1]) / 1e6, p[2])
    secuencia = [r["estado"] for r in cerrados]
    assert secuencia == [c.DESCONOCIDO, c.APAGADO, c.ARRANQUE, c.REPOSO, c.CAPTURA, c.REPOSO, c.SALUDO,
                         c.ESCUCHA, c.ENVIO, c.ESPERA, c.HABLANDO, c.ESCUCHA]
    hablando = next(r for r in cerrados if r["estado"] == c.HABLANDO)
    # en vivo, la ventana del cambio puede caer en el estado que termina: ±1 ventana
    assert abs(hablando["duracion_s"] - 3.0) < 0.02 and abs(hablando["i_media_ma"] - 400) <= 1
    assert abs(hablando["energia_j"] - 6.0) < 0.05 and hablando["siguiente"] == c.ESCUCHA


def test_autonomia():
    r = c.autonomia(p_reposo_mw=500, e_int_j=10, t_int_s=10, capacidad_mah=2000, v_bateria=3.7, eficiencia=0.85)
    assert r["0_interacciones_h"]["horas"] == round(2000 * 3.7 * 0.85 / 500, 1)
    assert r["30_interacciones_h"]["p_media_mw"] > 500


def test_reposo_profundo_y_avisos():
    """Red apagada → reposo profundo; una captura sin wake vuelve a él; un aviso de error es hablar."""
    assert c.estado_de("[CPU] 80 MHz") == c.REPOSO_PROF
    assert c.estado_de("[CPU] 240 MHz") is None
    assert c.estado_de("[NEO] Frase 1.2: 31000 muestras (1.95s)") == c.HABLANDO
    assert c.estado_de("[NEO] Frase 0.1: 8000 muestras (0.50s)") is None   # saludo: ya es SALUDO
    assert c.AGREGADO[c.REPOSO_PROF] == "reposo"


def test_agregador_junta_ventanas_en_bloques():
    agr = c.Agregador(1.0)
    salidas = [agr.linea(k * 10_000, 10, 1000 + k % 2 * 200, 1500 + k, 4000) for k in range(250)]
    lineas = [x for x in salidas if x] + [agr.cerrar()]
    assert len(lineas) == 3                                      # 1 s + 1 s + 0,5 s
    _, us, n, i, imax, v = lineas[0].strip().split(",")
    assert (int(us), int(n), int(i), int(imax), int(v)) == (0, 1000, 1100, 1599, 4000)
    m, _ = c.leer(lineas)
    assert len(m["t"]) == 3 and m["i"][0] == 110.0


def test_descarga_completa():
    """2 h a 200 mA con la tensión bajando de 4,1 a 3,1 V, un brownout a 1,5 h y el corte."""
    lineas = []
    for k in range(7200 + 600):                                  # bloques de 1 s; 10 min tras el corte
        vivo = k < 7200
        ma, mv = (200, round(4100 - k / 7200 * 1000)) if vivo else (0, 0)
        lineas.append(f"I,{k * 1_000_000},1000,{ma * 10},{ma * 10 + 100},{mv}")
    lineas += ["N,5400000000,Brownout detector was triggered", "N,5400500000,rst:0xf (BROWNOUT_RST),boot:0x8",
               "N,5401000000,ESP-ROM:esp32s3-20210327", "N,6000000000,[TIMING] wake_detectado 123"]
    m, ev = c.leer(sorted(lineas, key=lambda x: int(x.split(",")[1])))
    r = c.analizar_descarga(m, ev)
    assert r["duracion_h"] == 2.0
    assert abs(r["carga_mah"] - 400) < 0.5                       # 200 mA × 2 h
    assert r["corte_detectado"] and r["reinicios"] == 1 and r["brownouts"] == 1
    assert r["brownouts_h"] == [1.5] and r["interacciones"] == 1
    assert abs(r["v_bat_inicio_v"] - (4.1 + 0.02)) < 0.02         # + caída en el shunt (200 mA × 0,1 Ω)


def test_sesiones_sin_log():
    """Reposo 100 mA a 4 V; conversación de 100 s con 2 interacciones: 50 s a 300 mA y 50 s a 100 mA."""
    def sesion(tramos):
        lineas, t = [], 0.0
        for dur, ma in tramos:
            for _ in range(round(dur / 0.01)):
                lineas.append(f"I,{round(t * 1e6)},10,{ma * 10},{ma * 10 + 20},4000")
                t = round(t + 0.01, 6)
        return c.resumen_sesion(c.leer(lineas)[0])

    reposo = sesion([(60, 100)])
    conv = sesion([(25, 300), (25, 100), (25, 300), (25, 100)])
    res = c.analizar_sesiones([reposo], [conv], interacciones=2, capacidad_mah=1000)
    assert abs(res["reposo"]["i_media_ma"] - 100) < 0.5
    assert abs(res["conversacion"]["i_media_ma"] - 200) < 0.5
    # Extra por interacción: (200 − 100) mA × 100 s / 2 = 5000 mA·s → 1,389 mAh; × 4 V = 20 J
    assert abs(res["conversacion"]["extra_por_interaccion_mah"] - 1.389) < 0.01
    assert abs(res["conversacion"]["extra_por_interaccion_j"] - 20) < 0.2
    assert res["autonomia_estimada"]["0_interacciones_h"]["horas"] == 10.0    # 1000 mAh / 100 mA
    assert res["autonomia_estimada"]["10_interacciones_h"]["horas"] < 10.0


def test_sesion_desde_s_descarta_el_principio():
    """120 s a 166 mA (aún con WiFi) y 60 s a 133 mA: desde 120 s solo cuenta el reposo profundo."""
    lineas, t = [], 0.0
    for dur, ma in ((120, 166), (60, 133)):
        for _ in range(round(dur / 0.01)):
            lineas.append(f"I,{round(t * 1e6)},10,{ma * 10},{ma * 10 + 20},3700")
            t = round(t + 0.01, 6)
    m = c.leer(lineas)[0]
    assert c.resumen_sesion(m)["i_media_ma"] > 150
    r = c.resumen_sesion(m, desde_s=120)
    assert abs(r["i_media_ma"] - 133) < 0.5 and abs(r["tiempo_s"] - 60) < 0.1
