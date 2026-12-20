# Sesiones de consumo del 23/11 desde la batería — notas

Datos: `firmware/logs/consumo/20261123_*.log` (registrador D1 Mini + INA219 entre el TP4056 y el
MT3608, sin el log de NEO). Informe: `informe_sesiones.md` y `sesiones.json`, generados con:

```bash
cd firmware
python tools/consumo.py offset logs/consumo/20261123_055916_offset.log          # −0,27 mA
python tools/consumo.py sesiones \
  --reposo logs/consumo/20261123_061320_reposo_silencio.log logs/consumo/20261123_063239_reposo_ruido.log \
  --reposo-desde-s 120 0 \
  --conversacion logs/consumo/20261123_064344_conversacion.log \
  --offset-ma -0.27 --capacidad-mah 5400 --salida ../docs/metrics/consumo_20261123
```

## Resultados

| Sesión | Tiempo | I media | P media | Lectura |
|---|---|---|---|---|
| Reposo en silencio | 480 s (de 600) | **133,3 mA** | 496 mW | Reposo profundo (WiFi apagado). Los primeros 119 s, a 166 mA, NEO aún no había entrado en él: se descartan con `--reposo-desde-s 120` |
| Reposo con ruido | 600 s | **145,4 mA** | 536 mW | El VAD despierta la captura con el ruido: p95 de 196 mA. Ningún pico de más de 227 mA, así que NEO no saludó en los 10 min (el saludo por el altavoz pasa de 2 A) |
| Reposo, media de las dos | 1080 s | **140,0 mA** | 518 mW a 3,70 V | |
| Conversación | 184 s | **199,0 mA** | 746 mW | Picos de 2,2–2,7 A con el altavoz |

## Lo que falta para cerrar el paso

- **Interacciones de la sesión de conversación.** No se recuerdan ni están anotadas. En
  la corriente se ven 4 tramos con el altavoz activo (hacia los 10, 25–35, 75–85 y 125–130 s), pero
  un tramo no es por fuerza una interacción completa: sin el número contado no se publica el coste
  por interacción. Si fueron 4, cada una cuesta unos 10,5 J (0,75 mAh) sobre el reposo.
  La sesión duró 3 min, no los ~15 del protocolo con 10 interacciones: **se repite** con las
  interacciones contadas.
- **Autonomía.** Pack de 3 celdas de 1800 mAh en paralelo: **5400 mAh nominales**, sin medir con el
  Tester18650. Con el reposo medido salen **38,6 h** (reposo + 0 interacciones/h). Es una estimación
  sobre la capacidad nominal; la valida la descarga completa (paso 4).

## Observaciones

- **Caídas de tensión con el altavoz:** en la conversación la entrada del elevador baja hasta 2,71 V
  con picos de 2,2 A. Eso supone ~1 V de caída en el camino celdas → TP4056 (DW01 + FS8205A) →
  shunt → cables. A 2,7 V queda poco margen sobre el corte del DW01 (~2,4 V) y el MT3608 puede
  dejar de dar 5 V: riesgo de reinicio con la batería baja. Cables cortos y gruesos en la placa
  perforada.
- **Salto de tensión a los 45 s de la conversación:** de 3,68 a 3,94 V y se queda ahí, sin cambio
  de corriente. Parece el cargador del TP4056 conectado a mitad de sesión. La corriente medida sigue
  siendo la de NEO, pero la tensión ya no es la de las celdas.
