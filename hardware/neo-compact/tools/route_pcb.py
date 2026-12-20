#!/usr/bin/env python3
"""
route_pcb.py — Ruteo de la placa compacta (fase 4). Se ejecuta con el Python de KiCad:

  python route_pcb.py --stage route [--passes N]   # A: Freerouting (señales y GND al plano In1.Cu)
  python route_pcb.py --stage widen                # B: ensancha las pistas de potencia donde hay sitio
  python route_pcb.py --stage planes               # C: GND en las caras exteriores y cosido

Reutiliza las funciones de NEO Lite (../neo-lite/tools/route_pcb.py): franjas de exclusión en el
borde para el DSN, limpieza de tramos colgantes, zonas de GND, cosido y vías por fragmento.
Freerouting 2.6.0 con Java 25 (FREEROUTING_JAR y FREEROUTING_JAVA; por defecto, `java`): con la
2.1.0 de NEO Lite esta placa quedaba con 13 conexiones sin rutear y la 2.6.0 las rutea todas.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_pcb import PCB, NETCLASSES, WIDE  # noqa: E402  (esta placa)

# route_pcb.py de NEO Lite, cargado por ruta: tiene el mismo nombre que este archivo
_spec = importlib.util.spec_from_file_location(
    "lite_route_pcb", os.path.join(HERE, "..", "..", "neo-lite", "tools", "route_pcb.py"))
lr = importlib.util.module_from_spec(_spec)
if not hasattr(pcbnew.ZONE, "SetDoNotAllowCopperPour"):     # KiCad 10 lo llama SetDoNotAllowZoneFills
    pcbnew.ZONE.SetDoNotAllowCopperPour = pcbnew.ZONE.SetDoNotAllowZoneFills
_spec.loader.exec_module(lr)

lr.PCB = PCB
JAR = os.environ.get("FREEROUTING_JAR", os.path.join(HERE, "freerouting.jar"))
JAVA = os.environ.get("FREEROUTING_JAVA", "java")
# Cara superior bajo el cuerpo del ESP32-S3 (U4 en 110/144,25, girado 180°), sin la fila de pads:
# ni pistas ni vías, para que el GND superior quede entero bajo el módulo (como en NEO Lite)
MODULE_KEEPOUT = (102.4, 132.65, 117.6, 150.15)
# pads expuestos con conexión directa al plano (sin alivio térmico)
FULL_PADS = (("U4", "41"), ("U5", "17"), ("U1", "25"), ("U7", "9"))
CLEAR = 0.15         # separación mínima de cobre (la de las clases de neta)
EDGE = 0.3           # separación cobre-borde


def holes_of(board, skip=None):
    """(posición, diámetro) de cada taladro: vías y pads pasantes (también los NPTH, como el puerto del
    micrófono)."""
    # ojo: los objetos de SWIG son envoltorios nuevos en cada llamada; se compara por UUID, y las
    # posiciones se copian porque GetPosition() devuelve una referencia al objeto
    sk = skip.m_Uuid.AsString() if skip else None
    out = [(pcbnew.VECTOR2I(v.GetPosition()), v.GetDrill()) for v in board.GetTracks()
           if v.GetClass() == "PCB_VIA" and v.m_Uuid.AsString() != sk]
    out += [(pcbnew.VECTOR2I(p.GetPosition()), max(p.GetDrillSize().x, p.GetDrillSize().y))
            for fp in board.GetFootprints() for p in fp.Pads() if p.HasHole()]
    return out


def hole_ok(pos, drill, holes, hmin):
    """Distancia entre bordes de taladro >= hmin con todos (JLCPCB: 0,5 mm, sea cual sea la neta)."""
    return all((pos - q).EuclideanNorm() - (drill + d) / 2 >= hmin for q, d in holes)


def _drag(v, tracks, p):
    """Mueve la vía `v` a `p` y arrastra los extremos de pista que caen dentro de ella (Freerouting no
    siempre termina la pista en el centro exacto de la vía)."""
    p0, r = pcbnew.VECTOR2I(v.GetPosition()), v.GetWidth(pcbnew.F_Cu) / 2
    d = p - p0
    for t in tracks:
        if t.GetNetCode() != v.GetNetCode():
            continue
        if (t.GetStart() - p0).EuclideanNorm() <= r:
            t.SetStart(t.GetStart() + d)
        if (t.GetEnd() - p0).EuclideanNorm() <= r:
            t.SetEnd(t.GetEnd() + d)
    v.SetPosition(p)


def fix_hole_spacing(board):
    """Freerouting no conoce la distancia mínima entre taladros. Cada vía sin bloquear que la incumple
    se desplaza en pasos de 0,05 mm (hasta 0,4 mm), arrastrando sus pistas, hasta la primera posición
    que cumple taladros y separación de cobre."""
    hmin = board.GetDesignSettings().m_HoleToHoleMin
    tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
    items = tracks + vias + [p for fp in board.GetFootprints() for p in fp.Pads()]
    bb = board.GetBoardEdgesBoundingBox()
    edge = (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())
    fixed, left = 0, []
    for v in vias:
        holes = holes_of(board, skip=v)
        if hole_ok(v.GetPosition(), v.GetDrill(), holes, hmin):
            continue
        if v.IsLocked():
            left.append(f"{v.GetNetname()} (bloqueada)")
            continue
        p0 = pcbnew.VECTOR2I(v.GetPosition())
        mine = [t for t in tracks if t.GetNetCode() == v.GetNetCode()]
        moved = False
        for step in range(1, 9):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                p = pcbnew.VECTOR2I(p0.x + dx * lr.mm(0.05 * step), p0.y + dy * lr.mm(0.05 * step))
                saved = [(t, pcbnew.VECTOR2I(t.GetStart()), pcbnew.VECTOR2I(t.GetEnd())) for t in mine]
                _drag(v, mine, p)
                if hole_ok(p, v.GetDrill(), holes, hmin) and _clear(v, items) and \
                        all(_fits(board, t, items, edge) for t, a, b in saved if (a, b) != (t.GetStart(), t.GetEnd())):
                    moved = True
                    break
                for t, a, b in saved:
                    t.SetStart(a)
                    t.SetEnd(b)
                v.SetPosition(p0)
            if moved:
                break
        fixed += moved
        if not moved:
            left.append(v.GetNetname())
    return fixed, left


def _clear(v, items):
    """La vía `v` respeta la separación mínima de cobre con todo lo de otra neta, en las capas de señal."""
    for layer in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        s = v.GetEffectiveShape(layer)
        for it in items:
            if it is v or it.GetNetCode() == v.GetNetCode() or not it.IsOnLayer(layer):
                continue
            if s.Collide(it.GetEffectiveShape(layer), lr.mm(CLEAR) - 1):
                return False
    return True


def freeroute(board, passes):
    """Freerouting sobre una copia con las exclusiones; importa el SES en `board` y devuelve las
    conexiones que dejó sin rutear (la comprobación por neta la hace KiCad después). In1.Cu va al DSN como plano de GND: Freerouting baja cada pad de GND a él con una vía."""
    copy = pcbnew.LoadBoard(PCB)
    lr.edge_keepouts(copy)
    for z in [z for z in copy.Zones() if z.GetIsRuleArea() and z.GetLayer() == pcbnew.F_Cu]:
        z2 = z.Duplicate()                          # la franja del borde también en In2.Cu
        z2.SetLayer(pcbnew.In2_Cu)
        copy.Add(z2)
    lr.rect_keepout(copy, MODULE_KEEPOUT, vias=True)
    with tempfile.TemporaryDirectory() as td:
        dsn, ses = os.path.join(td, "b.dsn"), os.path.join(td, "b.ses")
        if not pcbnew.ExportSpecctraDSN(copy, dsn):
            raise SystemExit("no se pudo exportar el DSN")
        if os.environ.get("NEO_KEEP_DSN"):          # depuración: copia del DSN exportado
            shutil.copy(dsn, os.environ["NEO_KEEP_DSN"])
        cmd = [JAVA, "-jar", JAR, "-de", dsn, "-do", ses, "-mp", str(passes), "-mt", "1",
               f"--router.max_passes={passes}", "--router.job_timeout=00:05:00", "--gui.enabled=false"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=420)
        log = [ln for ln in (r.stdout + r.stderr).splitlines() if "JAVA_TOOL" not in ln]
        if not os.path.exists(ses):
            print("\n".join(log[-30:]))
            raise SystemExit("Freerouting no generó el SES")
        final = [ln for ln in log if "final score" in ln]
        # la comprobación que vale es la de KiCad (unrouted_signals) después de importar
        print("Freerouting" + (final[-1].split("final score")[-1] if final else ": " + " / ".join(log[-3:])))
        if not final:
            raise SystemExit("Freerouting no terminó")
        if not pcbnew.ImportSpecctraSES(board, ses):
            raise SystemExit("no se pudo importar el SES")
    return int(re.search(r"\((\d+) unrouted", final[-1]).group(1))


def unrouted_signals():
    """Conexiones pendientes que no son de GND, según el DRC de KiCad sobre el PCB guardado."""
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "drc.json")
        subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "-o", out, PCB],
                       check=True, capture_output=True)
        with open(out, encoding="utf-8") as f:
            d = json.load(f)
    return [u["items"][0]["description"] for u in d["unconnected_items"]
            if "[GND]" not in u["items"][0]["description"]]


def safe_cleanup():
    """remove_dangling de NEO Lite sobre el PCB guardado, deshecho si deja alguna señal sin conectar:
    a veces da por suelto un extremo que sí conecta y borra en cascada una cadena entera (pasó con
    BAT en C16 y con I2C_SCL en R18)."""
    before = len(unrouted_signals())
    with tempfile.TemporaryDirectory() as td:
        keep = os.path.join(td, "antes.kicad_pcb")
        shutil.copy(PCB, keep)
        board = pcbnew.LoadBoard(PCB)
        n = lr.remove_dangling(board)
        pcbnew.SaveBoard(PCB, board)
        if len(unrouted_signals()) > before:
            shutil.copy(keep, PCB)
            print(f"limpieza de tramos colgantes deshecha: cortaba señales ({n} tramos)")
        else:
            print(f"tramos duplicados o colgantes eliminados: {n}")
    return pcbnew.LoadBoard(PCB)


def stage_route(passes):
    board = pcbnew.LoadBoard(PCB)
    if any(t.GetClass() == "PCB_TRACK" and not t.IsLocked() for t in board.GetTracks()):
        raise SystemExit("el PCB ya tiene pistas: regenerar antes con build_pcb.py")
    left = freeroute(board, passes)
    print(f"Freerouting deja {left} conexiones sin rutear (las de GND las cierran los planos)")
    pcbnew.SaveBoard(PCB, board)
    if os.environ.get("NEO_KEEP_RAW"):              # depuración: PCB recién importado
        shutil.copy(PCB, os.environ["NEO_KEEP_RAW"])
    # las vías importadas no dan su taladro real (ni conectividad) hasta guardar y volver a cargar
    board = safe_cleanup()
    odd = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA"
           and v.GetWidth(pcbnew.F_Cu) - v.GetDrill() < 2 * board.GetDesignSettings().m_ViasMinAnnularWidth]
    for v in odd:      # Freerouting 2.6.0 mezcla a veces el diámetro de una vía con el taladro de otra
        v.SetDrill(v.GetWidth(pcbnew.F_Cu) - lr.mm(0.3))
    fixed, left = fix_hole_spacing(board)
    print(f"vías con anillo corregido: {len(odd)}; separadas por distancia entre taladros: {fixed}"
          + (f"; sin resolver: {left}" if left else ""))
    pcbnew.SaveBoard(PCB, board)
    pend = unrouted_signals()
    if pend:
        raise SystemExit(f"{len(pend)} conexiones de señal sin rutear:\n  " + "\n  ".join(pend))
    print("todas las señales ruteadas")


def _fits(board, t, items, edge):
    """La pista `t`, con su anchura actual, respeta CLEAR con todo lo de otra neta en su cara y EDGE con el borde."""
    layer = t.GetLayer()
    s = t.GetEffectiveShape(layer)
    for it in items:
        if it is t or it.GetNetCode() == t.GetNetCode() or not it.IsOnLayer(layer):
            continue
        if s.Collide(it.GetEffectiveShape(layer), lr.mm(CLEAR)):
            return False
    half = t.GetWidth() / 2 + lr.mm(EDGE)
    l, tp, r, b = edge
    return all(l + half <= p.x <= r - half and tp + half <= p.y <= b - half for p in (t.GetStart(), t.GetEnd()))


def stage_widen():
    """Ensancha cada tramo de las clases de WIDE al máximo que cabe (objetivo, 0,7, 0,6, 0,5 mm).
    Junto a pines de paso fino el tramo no cabe y se queda en 0,4 mm: el estrechamiento es local."""
    board = pcbnew.LoadBoard(PCB)
    target = {}
    for cls, w in WIDE.items():
        for n in NETCLASSES[cls]["nets"]:
            target[n] = w
    tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    items = list(tracks) + [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA"] + \
        [p for fp in board.GetFootprints() for p in fp.Pads()]
    bb = board.GetBoardEdgesBoundingBox()
    edge = (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())
    stats = {}
    for t in tracks:
        name = t.GetNetname()
        if name not in target:
            continue
        w0 = t.GetWidth()
        steps = [w for w in (target[name], 0.7, 0.6, 0.5) if lr.mm(w) > w0 and w <= target[name]]
        for w in sorted(set(steps), reverse=True):
            t.SetWidth(lr.mm(w))
            if _fits(board, t, items, edge):
                break
            t.SetWidth(w0)
        k = stats.setdefault(name, [0.0, 0.0])
        k[0] += pcbnew.ToMM(t.GetLength())
        if t.GetWidth() >= lr.mm(target[name]) - 1:
            k[1] += pcbnew.ToMM(t.GetLength())
    pcbnew.SaveBoard(PCB, board)
    for name, (tot, wide) in sorted(stats.items()):
        print(f"{name:10s} {tot:6.1f} mm, {100 * wide / tot if tot else 0:5.1f} % a {target[name]} mm")


MOUNT_KEEP = 2.5     # radio libre de cobre añadido alrededor de H1/H2: arandela o cabeza de M2 (kicad-verify)


def _off_mount(board, pos):
    """True si una vía en pos queda fuera del círculo de apoyo de los tornillos."""
    lim = lr.mm(MOUNT_KEEP + lr.VIA_D / 2)
    return all((pos - fp.GetPosition()).EuclideanNorm() >= lim
               for fp in board.GetFootprints() if fp.GetReference().startswith("H"))


def stitch_fragments(board):
    """Como stitch_fragments de NEO Lite, con márgenes ajustados a las reglas en vez de 1 mm fijo: en
    esta placa los fragmentos junto al USB-C y al cargador miden 0,6–10 mm² y ahí no cabía la vía.
    Una vía de GND por fragmento sin vía ni pad pasante de GND, en el primer punto de una rejilla de
    0,1 mm donde la vía entera cae en el relleno de esta cara y el centro en el de la otra, con la
    distancia entre taladros y la separación de cobre en las dos caras."""
    gnd = board.FindNet("GND")
    zones = [z for z in board.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()]
    hmin = board.GetDesignSettings().m_HoleToHoleMin
    th_gnd = [(p.GetPosition(), max(p.GetSize().x, p.GetSize().y) // 2 + lr.mm(0.5))
              for fp in board.GetFootprints() for p in fp.Pads() if p.HasHole() and p.GetNetname() == "GND"]
    items = [t for t in board.GetTracks()] + [p for fp in board.GetFootprints() for p in fp.Pads()]
    r = lr.VIA_D / 2
    ring = [(0, 0), (r, 0), (-r, 0), (0, r), (0, -r)]
    added = 0
    for z in zones:
        layer = z.GetLayer()
        other = [o for o in zones if o.GetLayer() != layer]
        polys = z.GetFilledPolysList(layer)
        for i in range(polys.OutlineCount()):
            o = polys.Outline(i)
            gvias = [v.GetPosition() for v in board.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"]
            if any(o.PointInside(p) for p in gvias) or any(o.PointInside(p, acc) for p, acc in th_gnd):
                continue
            bb = o.BBox()
            done = False
            y = bb.GetTop()
            while y <= bb.GetBottom() and not done:
                x = bb.GetLeft()
                while x <= bb.GetRight() and not done:
                    c = pcbnew.VECTOR2I(x, y)
                    pts = [pcbnew.VECTOR2I(x + lr.mm(dx), y + lr.mm(dy)) for dx, dy in ring]
                    if all(o.PointInside(p) for p in pts) and \
                            any(oz.HitTestFilledArea(oz.GetLayer(), c) for oz in other) and \
                            _off_mount(board, c) and hole_ok(c, lr.mm(lr.VIA_DRILL), holes_of(board), hmin):
                        v = pcbnew.PCB_VIA(board)
                        v.SetPosition(c)
                        v.SetWidth(lr.mm(lr.VIA_D))
                        v.SetDrill(lr.mm(lr.VIA_DRILL))
                        v.SetNet(gnd)
                        if _clear(v, items):
                            board.Add(v)
                            items.append(v)
                            added += 1
                            done = True
                    x += lr.mm(0.1)
                y += lr.mm(0.1)
    return added


def stage_planes():
    board = pcbnew.LoadBoard(PCB)
    if any(z.GetNetname() == "GND" and z.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu) for z in board.Zones()):
        raise SystemExit("el PCB ya tiene zonas de GND en las caras exteriores")
    for ref, num in FULL_PADS:
        for pad in board.FindFootprintByReference(ref).Pads():
            if pad.GetNumber() == num:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    # pads SMD de GND sin alivio térmico: GND no va en pistas y, entre pines de 0,5 mm, los radios del
    # alivio no caben (starved_thermal) y el pad quedaba aislado del plano
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == "GND" and pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    lr.gnd_zones(board)
    lr.fill(board)
    before = {v.m_Uuid.AsString() for v in board.GetTracks() if v.GetClass() == "PCB_VIA"}
    n = lr.stitch(board)
    lr.fill(board)
    stitched = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA" and v.m_Uuid.AsString() not in before]
    # el cosido de NEO Lite solo mira F.Cu y B.Cu: se quitan las vías que pisan pistas de In2.Cu
    items = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"] + \
        [p for fp in board.GetFootprints() for p in fp.Pads()]
    # y las que caen bajo la arandela de los tornillos de montaje
    inner = [v for v in stitched if not _clear(v, items) or not _off_mount(board, v.GetPosition())]
    for v in inner:
        board.Remove(v)
    stitched = [v for v in stitched if v not in inner]
    lr.fill(board)
    dropped = len(inner) + lr.unstitch_dangling(board, stitched)
    if dropped:
        lr.fill(board)
    gz = [z for z in board.Zones() if z.GetNetname() == "GND"]
    for z in gz:
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
    lr.fill(board)
    for _ in range(4):
        k = stitch_fragments(board)
        if not k:
            break
        n += k
        lr.fill(board)
    for z in gz:
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    lr.fill(board)
    pcbnew.SaveBoard(PCB, board)
    tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    length = sum(pcbnew.ToMM(t.GetLength()) for t in tracks)
    print(f"{len(tracks)} tramos ({length:.0f} mm), {len(vias)} vías ({n - dropped} de cosido de GND)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("route", "widen", "planes"), required=True)
    ap.add_argument("--passes", type=int, default=100)
    a = ap.parse_args()
    {"route": lambda: stage_route(a.passes), "widen": stage_widen, "planes": stage_planes}[a.stage]()


if __name__ == "__main__":
    sys.exit(main())
