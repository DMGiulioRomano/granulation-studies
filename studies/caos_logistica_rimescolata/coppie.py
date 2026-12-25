#!/usr/bin/env python3
"""Le coppie mappa / rimescolata di `caos_logistica` (issue #103).

    .venv/bin/python studies/caos_logistica_rimescolata/coppie.py scrivi
    .venv/bin/python studies/caos_logistica_rimescolata/coppie.py controlla

`scrivi` rigenera lo `study.yml` accanto a questo file: per ogni `r` di
`caos_logistica` passa il documento dello stack a `rimescola.py` della tesi, che
sorteggia le attese realizzate dal motore, e ne raccoglie l'inviluppo a gradini.
La tesi si legge e basta; TESI_DIR ne indica il clone (default
~/github/musEl-ConsAq/GRDM-TESI-BIENNIO).

`controlla` rilegge col motore i documenti generati dai due studi (`make stack`)
e confronta i grani: devono differire solo per l'ordine delle attese. Se c'e'
anche l'audio (`make render`) ne confronta il livello. Esce con 1 se una coppia
non torna.
"""
import copy
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml

QUI = Path(__file__).resolve().parent
RADICE = QUI.parents[1]
sys.path.insert(0, str(RADICE / "src"))

from granstudies import engine_bridge  # noqa: E402

MAPPA, RIMESCOLATA = "caos_logistica", "caos_logistica_rimescolata"
TESI = Path(os.environ.get("TESI_DIR", "~/github/musEl-ConsAq/GRDM-TESI-BIENNIO")).expanduser()
SEME = 1441
ANTICIPO = 1e-4       # quello di rimescola.py
TOLLERANZA = 1e-9     # secondi: un campione a 48 kHz sono 2e-5
CAMPI = ("duration", "pointer_pos", "pitch_ratio", "volume", "pan", "sample_table", "envelope_table")


class _Dumper(yaml.SafeDumper):
    """Le liste su righe piene invece di un punto per riga."""


_Dumper.add_representer(
    list, lambda d, v: d.represent_sequence("tag:yaml.org,2002:seq", v, flow_style=True))


def documento(studio, combinazione):
    return RADICE / "generated" / studio / combinazione / "yaml" / "stack" / "stack.yml"


def grani(percorso):
    gen = engine_bridge.load_generator(str(percorso), samples_dir=str(RADICE / "samples"))
    (stream,) = gen.streams
    (voce,) = stream.voices
    return voce


def gradini(percorso):
    """L'inviluppo a gradini che `rimescola.py` scrive per un documento con la mappa."""
    doc = yaml.safe_load(Path(percorso).read_text(encoding="utf-8"))
    (stream,) = doc["streams"]
    # `stack:` scrive sempre `normalized`, che rimescola.py rifiuta. Qui non c'e'
    # nessun envelope, quindi i due modi danno gli stessi grani.
    if any(isinstance(v, (list, dict)) for v in (stream["maps"]["m1"]["r"], stream["grain"]["duration"])):
        sys.exit("`r` e `grain.duration` devono essere numeri fermi.")
    stream["time_mode"] = "absolute"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pge = tmp / "pge"
        pge.mkdir()
        (pge / "src").symlink_to(RADICE / "engine" / "src")
        (pge / "refs").symlink_to(RADICE / "samples")
        (tmp / "in.yml").write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
        subprocess.run([sys.executable, str(TESI / "esempi/mappe-caotiche/rimescola.py"),
                        str(tmp / "in.yml"), str(tmp / "out.yml"), "--seme", str(SEME)],
                       check=True, cwd=tmp, env={**os.environ, "PGE_DIR": str(pge)})
        (nuovo,) = yaml.safe_load((tmp / "out.yml").read_text(encoding="utf-8"))["streams"]
    # rimescola.py accorcia `duration` alla coda dell'ultimo grano. Qui la durata
    # resta quella della mappa, cosi' i due file sono lunghi uguale, e un ultimo
    # gradino manda oltre la fine il grano che verrebbe dopo.
    ultimo = nuovo["duration"] - stream["grain"]["duration"]
    punti = nuovo["grain"]["iot"]["points"] + [[ultimo - ANTICIPO, float(stream["duration"])]]
    return {"type": "step", "time_unit": "absolute", "points": punti}


def scrivi():
    sorgente = yaml.safe_load((RADICE / "studies" / MAPPA / "study.yml").read_text(encoding="utf-8"))
    subprocess.run([sys.executable, "-m", "granstudies", "stack", MAPPA], check=True, cwd=RADICE,
                   env={**{k: v for k, v in os.environ.items() if k != "COMBO"},
                        "PYTHONPATH": str(RADICE / "src")})
    stati = {f"{r}": {"base.grain.iot": gradini(documento(MAPPA, f"maps.m1.r={r}"))}
             for r in sorgente["for_each"]["base.maps.m1.r"]["values"]}
    nuovo = copy.deepcopy(sorgente)
    nuovo["study_id"] = RIMESCOLATA
    nuovo["title"] = "Le attese della mappa logistica in ordine sorteggiato"
    del nuovo["base"]["maps"], nuovo["base"]["grain"]["iot"]
    nuovo["for_each"] = {"r": stati}
    testa = (f"# gl-ls\n# Scritto da coppie.py: non si modifica a mano (issue #103).\n#\n"
             f"# `{MAPPA}` con le stesse attese fra i grani in ordine sorteggiato (seme {SEME}):\n"
             "# stessi valori, nessuna memoria. Tutto il resto e' identico. Lo stato `r` dice da\n"
             "# quale `r` della mappa vengono le attese; qui non c'e' nessuna mappa.\n\n")
    (QUI / "study.yml").write_text(
        testa + yaml.dump(nuovo, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=100),
        encoding="utf-8")
    print(f"scritto {QUI / 'study.yml'}")


def autocorrelazione(v):
    """Pearson fra ogni attesa e la successiva."""
    return float(np.corrcoef(v[:-1], v[1:])[0, 1])


def livello(studio, combinazione):
    import soundfile as sf

    f = RADICE / "generated" / studio / combinazione / "audio" / "stack" / "stack.aif"
    if not f.exists():
        return None
    x, sr = sf.read(f)
    return len(x) / sr, 20 * np.log10(np.sqrt((x ** 2).mean())), 20 * np.log10(np.abs(x).max())


def controlla():
    esito = 0
    sorgente = yaml.safe_load((RADICE / "studies" / MAPPA / "study.yml").read_text(encoding="utf-8"))
    for r in sorgente["for_each"]["base.maps.m1.r"]["values"]:
        ca, cb = f"maps.m1.r={r}", f"r={r}"
        a, b = grani(documento(MAPPA, ca)), grani(documento(RIMESCOLATA, cb))
        ta, tb = (np.array([g.onset for g in v]) for v in (a, b))
        da, db = np.diff(ta), np.diff(tb)
        prove = {
            "stesso numero di grani": len(a) == len(b),
            "stesso primo onset": ta[0] == tb[0],
            "ogni altro campo dei grani identico": len(a) == len(b) and all(
                getattr(x, c) == getattr(y, c) for x, y in zip(a, b) for c in CAMPI),
            "stesse attese": len(da) == len(db)
            and np.abs(np.sort(da) - np.sort(db)).max() < TOLLERANZA,
            "ordine diverso": len(da) != len(db) or np.abs(da - db).max() > ANTICIPO,
        }
        print(f"r={r}: {len(a)} e {len(b)} grani, attese {da.min() * 1e3:.1f}-{da.max() * 1e3:.1f} ms, "
              f"{len(np.unique(da.round(6)))} valori distinti al microsecondo, "
              f"autocorrelazione {autocorrelazione(da):+.2f} mappa, {autocorrelazione(db):+.2f} rimescolata")
        la, lb = livello(MAPPA, ca), livello(RIMESCOLATA, cb)
        if la and lb:
            print("  mappa       %.3f s, RMS %.2f dBFS, picco %.2f dBFS" % la)
            print("  rimescolata %.3f s, RMS %.2f dBFS, picco %.2f dBFS" % lb)
            prove["stessa durata del file"] = la[0] == lb[0]
            prove["stesso livello (RMS entro 0.1 dB)"] = abs(la[1] - lb[1]) < 0.1
        for nome, ok in prove.items():
            print(f"  {'ok' if ok else 'NO'}  {nome}")
            esito |= not ok
    return int(esito)


if __name__ == "__main__":
    comandi = {"scrivi": scrivi, "controlla": controlla}
    if len(sys.argv) != 2 or sys.argv[1] not in comandi:
        sys.exit(__doc__)
    sys.exit(comandi[sys.argv[1]]())
