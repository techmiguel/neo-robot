"""
Prueba de src/benchmark/prompt.py (evaluación del system prompt) con un LLM falso.
"""

import src.llm.client as client
from src.benchmark import prompt


def test_evaluar_con_historial(monkeypatch):
    llamadas = []

    def stream(messages, metricas=None):
        llamadas.append(messages)
        if metricas is not None:
            metricas.update(prompt_tokens=20, prompt_s=0.5)
        yield from ["Tokio. ", "Muy humano."] if len(llamadas) % 2 else ["东京"]

    monkeypatch.setattr(client, "_stream_crudo", stream)
    filas = prompt.evaluar("Eres NEO.", repeticiones=1, historial=True)

    libres = prompt.preguntas_libres()
    assert len(filas) == len(libres) == 24
    assert filas[0]["respuesta"] == "Tokio. Muy humano." and filas[0]["latino"]
    assert not filas[1]["latino"]   # respuesta cruda: sin el filtro de idioma de ask()
    assert filas[0]["prompt_tokens"] == 20 and filas[0]["prompt_s"] == 0.5
    # Con historial, la segunda pregunta lleva la primera y su respuesta
    assert llamadas[1][0] == {"role": "system", "content": "Eres NEO."}
    assert llamadas[1][1:3] == [{"role": "user", "content": libres[0][1]},
                                {"role": "assistant", "content": "Tokio. Muy humano."}]
    r = prompt.resumir(filas)
    assert r["n"] == 24 and r["no_latino"] == 12


def test_ciegas_y_puntuar(tmp_path):
    import csv
    import json
    from src.benchmark import prompt

    for nombre, resp in (("gemma", "Júpiter."), ("lfm3", "Saturno.")):
        filas = [{"id": "f01", "rep": r, "pregunta": "¿Planeta más grande?", "respuesta": resp} for r in (0, 1)]
        (tmp_path / f"{nombre}.json").write_text(json.dumps({"filas": filas}), encoding="utf-8")
    salida = tmp_path / "ciegas.csv"
    assert prompt.ciegas([tmp_path / "gemma.json", tmp_path / "lfm3.json"], salida) == 2   # solo la rep 0

    with open(salida, encoding="utf-8-sig") as f:
        filas = list(csv.DictReader(f))
    assert "gemma" not in salida.read_text(encoding="utf-8-sig")                        # a ciegas
    for r in filas:
        r["correcta"] = "sí" if r["respuesta"] == "Júpiter." else "no"
    with open(salida, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=filas[0].keys())
        w.writeheader()
        w.writerows(filas)
    tabla = prompt.puntuar(salida)
    assert "| gemma | 1 (100%) | 1 |" in tabla and "| lfm3 | 0 (0%) | 1 |" in tabla
