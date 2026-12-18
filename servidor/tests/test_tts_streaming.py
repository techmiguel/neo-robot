"""
Prueba del streaming de edge-tts (TTS_EDGE_STREAMING=1) sin red.

edge-tts se sustituye por un doble que entrega un MP3 real de Manuel
(tests/fixtures/tts_edge.mp3) en trozos de tamaño irregular, como llega de la red.

Uso:
    pytest tests/test_tts_streaming.py -v
"""

import asyncio
import random
from pathlib import Path

import numpy as np
import pytest

import src.tts.synthesizer as tts

MP3 = (Path(__file__).parent / "fixtures" / "tts_edge.mp3").read_bytes()


def communicate_falso(trozos, retardo=0.0, fallo=None):
    class Communicate:
        def __init__(self, texto, voice):
            pass

        async def stream(self):
            yield {"type": "WordBoundary"}
            for k, t in enumerate(trozos):
                if fallo is not None and k == fallo:
                    raise ConnectionError("se cortó la red")
                await asyncio.sleep(retardo)
                yield {"type": "audio", "data": t}
    return Communicate


def trocear(datos, semilla=0):
    rnd = random.Random(semilla)
    out, k = [], 0
    while k < len(datos):
        n = rnd.randint(40, 1500)
        out.append(datos[k:k + n])
        k += n
    return out


@pytest.fixture
def streaming(monkeypatch):
    monkeypatch.setenv("TTS_EDGE_STREAMING", "1")
    monkeypatch.delenv("TTS_PROVIDER", raising=False)


@pytest.mark.parametrize("semilla", [0, 1, 2])
async def test_incremental_igual_a_decodificar_entero(streaming, monkeypatch, semilla):
    monkeypatch.setattr(tts.edge_tts, "Communicate", communicate_falso(trocear(MP3, semilla)))
    trozos = [p async for p in tts.synthesize_stream("hola")]
    completo = np.frombuffer(tts._decodificar(MP3), dtype=np.int16)
    junto = np.frombuffer(b"".join(trozos), dtype=np.int16)

    assert len(trozos) > 3, "no se emitió por trozos"
    assert all(len(t) % 2 == 0 for t in trozos), "un trozo partió una muestra de 16 bits"
    assert abs(len(junto) - len(completo)) <= 1152   # ± 1 frame MP3
    n = min(len(junto), len(completo))
    assert np.abs(junto[:n].astype(int) - completo[:n]).max() <= 1


async def test_primer_trozo_antes_del_final(streaming, monkeypatch):
    monkeypatch.setattr(tts.edge_tts, "Communicate", communicate_falso(trocear(MP3), retardo=0.01))
    loop = asyncio.get_running_loop()
    t0 = loop.time()
    tiempos = [loop.time() - t0 async for _ in tts.synthesize_stream("hola")]
    assert tiempos[0] < tiempos[-1] / 3


async def test_marca_el_primer_byte(streaming, monkeypatch):
    monkeypatch.setattr(tts.edge_tts, "Communicate", communicate_falso(trocear(MP3)))
    marcas = {}
    [p async for p in tts.synthesize_stream("hola", marcas=marcas)]
    assert "primer_byte" in marcas


async def test_fallo_antes_de_audio_responde_piper(streaming, monkeypatch, tmp_path):
    modelo = tmp_path / "voz.onnx"
    modelo.write_bytes(b"x")
    monkeypatch.setenv("PIPER_MODEL", str(modelo))
    monkeypatch.setattr(tts.edge_tts, "Communicate", communicate_falso(trocear(MP3), fallo=0))
    monkeypatch.setattr(tts, "_sintetizar_piper", lambda texto: b"\x02\x00" * 800)
    assert [p async for p in tts.synthesize_stream("hola")] == [b"\x02\x00" * 800]


async def test_fallo_a_mitad_sube_la_excepcion(streaming, monkeypatch, tmp_path):
    modelo = tmp_path / "voz.onnx"
    modelo.write_bytes(b"x")
    monkeypatch.setenv("PIPER_MODEL", str(modelo))
    monkeypatch.setattr(tts.edge_tts, "Communicate", communicate_falso(trocear(MP3), fallo=30))
    recibidos = []
    with pytest.raises(ConnectionError):
        async for p in tts.synthesize_stream("hola"):
            recibidos.append(p)
    assert recibidos, "debía haber emitido audio antes del fallo"


async def test_sin_variable_entrega_un_solo_trozo(monkeypatch):
    monkeypatch.delenv("TTS_EDGE_STREAMING", raising=False)

    async def synthesize(texto, voz=None, marcas=None):
        return b"\x01\x00" * 10

    monkeypatch.setattr(tts, "synthesize", synthesize)
    assert [p async for p in tts.synthesize_stream("hola")] == [b"\x01\x00" * 10]
