# Consumo de NEO desde la batería, por sesiones — 2026-12-20 10:31

Punto de medida: batería (TP4056 → INA219 → entrada del MT3608), con las pérdidas del elevador. Offset restado: -0.27 mA. Sin el log de NEO: cada sesión se mide entera (ver docs/experimento-consumo.md).

| Sesión | Tiempo (s) | I media (mA) | I p95 (mA) | I máx (mA) | P media (mW) | V media | V mín |
|---|---|---|---|---|---|---|---|
| 20261123_061320_reposo_silencio.log | 480.0 | **133.3** | 133.9 | 147.2 | 496 | 3.719 | 3.711 |
| 20261123_063239_reposo_ruido.log | 600.0 | **145.4** | 196.5 | 226.6 | 536 | 3.691 | 3.645 |
| 20261123_064344_conversacion.log | 183.59 | **199.0** | 303.4 | 2742.0 | 746 | 3.844 | 2.712 |

**Reposo:** 140.0 mA, 518 mW a 3.703 V (1080.0 s en total).

## Autonomía estimada (5400.0 mAh)

| Uso | P media (mW) | Horas |
|---|---|---|
| reposo + 0 interacciones/h | 518 | **38.6** |
