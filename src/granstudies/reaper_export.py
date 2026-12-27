"""Genera un progetto Reaper (.rpp) dai documenti multi-stream.

Il gemello povero di ``sv_export``: dove il .sv porta gli envelope disegnati
sopra la waveform (vista analitica), il .rpp porta **solo gli audio** su una
timeline editabile — una traccia per voce logica, un item per istanza, al
proprio onset. Serve a lavorare (tagliare, spostare, mutare), non a leggere i
parametri: gli envelope restano in Sonic Visualiser.

Il .rpp consuma gli stem **grezzi** (``{base}__{stream_id}.aif``, quelli con
onset relativo che l'engine scrive in STEMS mode): Reaper posiziona l'item con
``POSITION``, quindi non serve nessuna copia paddata come in SV. I path sono
relativi alla cartella del progetto, cosi' spostare il repo non rompe i link.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import yaml


def _q(s: Any) -> str:
    """Stringa quotata per RPP. I nomi generati contengono ``=`` e ``.``
    (``fratelli_1__g0=5__d0=8.955``), che nudi confonderebbero il parser."""
    s = str(s).replace('"', "'")
    return f'"{s}"'


def document_to_rpp(
    yaml_path: str,
    audio_dir: str,
    out_path: str,
    process: str = "stack",
    sample_rate: int = 48000,
) -> Optional[str]:
    """Scrive il .rpp di un documento multi-stream. ``None`` se manca uno stem.

    Una traccia per nome-base (lo ``stream_id`` prima del primo ``__``, la
    voce logica), un item per stream del documento: le versioni della stessa
    voce finiscono in fila sulla stessa traccia, ognuna al proprio onset.
    """
    with open(yaml_path, "r", encoding="utf-8") as fh:
        doc = yaml.safe_load(fh) or {}

    doc_duration = float(doc.get("duration", 1.0) or 1.0)
    out_dir = os.path.dirname(os.path.abspath(out_path)) or "."

    tracks: Dict[str, List[str]] = {}
    for stream in doc.get("streams", []):
        stream_id = stream.get("stream_id", "stream")
        audio = os.path.join(audio_dir, f"{process}__{stream_id}.aif")
        if not os.path.exists(audio):
            print(f"[reaper] stem mancante per '{stream_id}': {audio} (esegui 'render --stem')")
            return None
        rel = os.path.relpath(os.path.abspath(audio), out_dir)
        onset = float(stream.get("onset", 0) or 0)
        duration = float(stream.get("duration", doc_duration))
        item = "\n".join([
            "    <ITEM",
            f"      POSITION {onset}",
            f"      LENGTH {duration}",
            f"      NAME {_q(stream_id)}",
            "      <SOURCE WAVE",
            f"        FILE {_q(rel)}",
            "      >",
            "    >",
        ])
        tracks.setdefault(stream_id.split("__", 1)[0], []).append(item)

    if not tracks:
        print(f"[reaper] nessuno stream in {yaml_path}")
        return None

    lines = [f'<REAPER_PROJECT 0.1 "7.0" 0', f"  SAMPLERATE {sample_rate} 0 0"]
    for name, items in tracks.items():
        lines.append("  <TRACK")
        lines.append(f"    NAME {_q(name)}")
        lines.extend(items)
        lines.append("  >")
    lines.append(">")

    os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return out_path
