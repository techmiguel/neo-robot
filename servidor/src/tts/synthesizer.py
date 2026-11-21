"""
Módulo 2.2 — TTS: texto → PCM crudo 16 kHz mono 16-bit.
Backend según TTS_PROVIDER (.env):
  edge  — edge-tts (Microsoft Neural, gratuito, requiere internet). Default.
          Si falla (sin internet, 403, tiempo agotado) y hay PIPER_MODEL, responde Piper:
          NEO habla siempre con Manuel salvo que no pueda.
  local — solo Piper (offline). Voz .onnx en PIPER_MODEL.
Con TTS_EDGE_STREAMING=1, synthesize_stream() entrega el audio de edge-tts por trozos
a medida que llega, en vez de esperar al MP3 completo.
"""

import asyncio
import io
import logging
import os
import time
from typing import AsyncIterator

import miniaudio
import edge_tts

VOZ_DEFAULT = "es-CU-ManuelNeural"
SAMPLE_RATE  = 16000  # igual que el micrófono → el ESP32 usa un solo rate para I2S
EDGE_TIMEOUT_S = 15   # sin internet edge-tts puede colgarse en el handshake

log = logging.getLogger(__name__)

_piper_voz = None   # se carga una vez (tarda ~1 s)


def _sintetizar_piper(texto: str) -> bytes:
    global _piper_voz
    from piper import PiperVoice
    if _piper_voz is None:
        _piper_voz = PiperVoice.load(os.getenv("PIPER_MODEL"))
    chunks = list(_piper_voz.synthesize(texto))
    if not chunks:
        return b""
    pcm = b"".join(c.audio_int16_bytes for c in chunks)
    # Las voces Piper salen a 22050 Hz: remuestrear al rate del ESP32
    return bytes(miniaudio.convert_frames(
        miniaudio.SampleFormat.SIGNED16, 1, chunks[0].sample_rate, pcm,
        miniaudio.SampleFormat.SIGNED16, 1, SAMPLE_RATE))


async def _sintetizar_mp3(texto: str, voz: str, marcas: dict | None = None) -> bytes:
    communicate = edge_tts.Communicate(texto, voice=voz)
    mp3 = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            if not mp3 and marcas is not None:
                marcas["primer_byte"] = time.time()   # separa el coste fijo de edge-tts
            mp3 += chunk["data"]
    return mp3


async def synthesize(texto: str, voz: str = VOZ_DEFAULT, marcas: dict | None = None) -> bytes:
    """Convierte texto en PCM crudo (16 kHz, mono, 16-bit, little-endian).

    Con `marcas`, edge-tts anota en marcas["primer_byte"] (time.time()) cuándo
    llegó el primer trozo de MP3.

    Defensivo: si el texto viene vacío o edge-tts no devuelve MP3, se retorna
    silencio corto en vez de reventar en miniaudio ("failed to decode data").
    Así el pipeline siempre emite un fin_respuesta válido al ESP32.
    """
    silencio = b"\x00" * (SAMPLE_RATE // 5 * 2)   # 200 ms
    if not texto or not texto.strip():
        return silencio

    if os.getenv("TTS_PROVIDER", "edge") == "local":
        pcm = await asyncio.to_thread(_sintetizar_piper, texto)   # CPU: no bloquear el loop
        return pcm or silencio

    try:
        mp3 = await asyncio.wait_for(_sintetizar_mp3(texto, voz, marcas), EDGE_TIMEOUT_S)
        if not mp3:
            raise RuntimeError("edge-tts no devolvió audio")
    except Exception as e:
        if not os.path.isfile(os.getenv("PIPER_MODEL") or ""):
            raise   # sin respaldo: el pipeline avisa al ESP32 con un error
        log.warning(f"[TTS] edge-tts falló ({type(e).__name__}: {e}) — respondo con Piper")
        pcm = await asyncio.to_thread(_sintetizar_piper, texto)
        return pcm or silencio

    decoded = miniaudio.decode(
        mp3,
        output_format=miniaudio.SampleFormat.SIGNED16,
        nchannels=1,
        sample_rate=SAMPLE_RATE,
    )
    return bytes(decoded.samples)


# ── Streaming (TTS_EDGE_STREAMING=1) ─────────────────────────────────────────
# PCM retenido al final de cada decodificación parcial: el último frame MP3 puede estar
# incompleto y el remuestreador 24→16 kHz tiene latencia, así que la cola de una
# decodificación parcial no coincide con la de la completa. 100 ms cubren ambos.
RETENER_BYTES = SAMPLE_RATE // 10 * 2
MIN_NUEVO_MP3 = 2048   # no redecodificar por cada trozo diminuto (~0,3 s de audio)


def _streaming_edge() -> bool:
    return os.getenv("TTS_EDGE_STREAMING", "0") == "1" and os.getenv("TTS_PROVIDER", "edge") != "local"


def _decodificar(mp3: bytes) -> bytes | None:
    try:
        d = miniaudio.decode(mp3, output_format=miniaudio.SampleFormat.SIGNED16,
                             nchannels=1, sample_rate=SAMPLE_RATE)
    except miniaudio.DecodeError:
        return None   # aún no hay un frame completo
    return bytes(d.samples)


async def _stream_edge_pcm(texto: str, voz: str, marcas: dict | None) -> AsyncIterator[bytes]:
    """PCM de edge-tts a medida que llega el MP3: redecodifica lo acumulado y emite lo nuevo.

    Redecodificar todo cada vez cuesta pocos ms en respuestas de segundos y evita los
    artefactos de decodificar frames sueltos (y una dependencia como ffmpeg).
    """
    it = edge_tts.Communicate(texto, voice=voz).stream().__aiter__()
    mp3 = bytearray()
    emitidos, decodificado_en = 0, 0
    while True:
        try:
            # Tiempo máximo entre trozos: sin internet, edge-tts puede colgarse
            chunk = await asyncio.wait_for(it.__anext__(), EDGE_TIMEOUT_S)
        except StopAsyncIteration:
            break
        if chunk["type"] != "audio":
            continue
        if not mp3 and marcas is not None:
            marcas["primer_byte"] = time.time()
        mp3 += chunk["data"]
        if len(mp3) - decodificado_en < MIN_NUEVO_MP3:
            continue
        decodificado_en = len(mp3)
        pcm = _decodificar(bytes(mp3))
        hasta = len(pcm) - RETENER_BYTES if pcm else 0
        if hasta > emitidos:
            yield pcm[emitidos:hasta]
            emitidos = hasta
    if not mp3:
        raise RuntimeError("edge-tts no devolvió audio")
    pcm = _decodificar(bytes(mp3)) or b""
    if len(pcm) > emitidos:
        yield pcm[emitidos:]


async def synthesize_stream(texto: str, voz: str = VOZ_DEFAULT,
                            marcas: dict | None = None) -> AsyncIterator[bytes]:
    """Como synthesize(), pero entrega el PCM por trozos a medida que se sintetiza.

    Sin TTS_EDGE_STREAMING=1 (o con Piper) entrega un único trozo: el de synthesize().
    Si edge-tts falla antes de emitir audio, responde Piper como synthesize(); si falla
    a mitad, la excepción sube y el que consume cierra con lo ya enviado.
    """
    if not _streaming_edge() or not texto or not texto.strip():
        yield await synthesize(texto, voz, marcas)
        return
    emitido = False
    try:
        async for pcm in _stream_edge_pcm(texto, voz, marcas):
            emitido = True
            yield pcm
    except Exception as e:
        if emitido or not os.path.isfile(os.getenv("PIPER_MODEL") or ""):
            raise
        log.warning(f"[TTS] edge-tts falló ({type(e).__name__}: {e}) — respondo con Piper")
        yield await asyncio.to_thread(_sintetizar_piper, texto) or b"\x00" * (SAMPLE_RATE // 5 * 2)


def pcm_a_wav(pcm: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Envuelve PCM crudo en cabecera WAV para reproducir en PC o guardar en disco."""
    import struct
    n_bytes = len(pcm)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + n_bytes, b"WAVE",
        b"fmt ", 16, 1, 1,
        sample_rate, sample_rate * 2, 2, 16,
        b"data", n_bytes,
    )
    return header + pcm
