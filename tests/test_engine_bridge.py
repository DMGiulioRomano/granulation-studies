"""Smoke test d'integrazione: rendering reale attraverso il submodule engine.

Richiede il submodule ``engine/`` inizializzato. Genera un sample sintetico,
renderizza un YAML minimale e verifica che esca audio non vuoto + partitura PDF.
"""
import os

import numpy as np
import soundfile as sf
import yaml
import pytest

from granstudies import engine_bridge


pytestmark = pytest.mark.skipif(
    not os.path.isdir(engine_bridge.ENGINE_SRC),
    reason="submodule engine non inizializzato",
)


def _minimal_doc(sample_name):
    return {
        "streams": [
            {
                "stream_id": "s",
                "onset": 0,
                "duration": 1,
                "sample": sample_name,
                "time_mode": "absolute",
                "density": 30,
                "distribution": 0.5,
                "grain": {"duration": 0.05, "envelope": "hanning"},
                "pitch": {"semitones": 0},
                "pointer": {"start": 0, "speed_ratio": 1},
                "pan": 0,
                "volume": -6,
            }
        ]
    }


@pytest.fixture
def studio(tmp_path):
    samples = tmp_path / "samples"
    samples.mkdir()
    sr = 44100
    t = np.arange(sr) / sr
    sf.write(str(samples / "test.wav"), 0.5 * np.sin(2 * np.pi * 220 * t), sr)

    yaml_path = tmp_path / "mini.yml"
    with open(yaml_path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(_minimal_doc("test.wav"), fh)
    return tmp_path, samples, yaml_path


def test_render_produces_nonempty_audio(studio):
    tmp_path, samples, yaml_path = studio
    out = tmp_path / "out.aif"
    generated = engine_bridge.render(
        str(yaml_path), str(out), samples_dir=str(samples)
    )
    assert generated
    audio_path = generated[0]
    assert os.path.exists(audio_path)
    data, sr = sf.read(audio_path)
    assert data.size > 0
    assert float(np.max(np.abs(data))) > 0.0   # non silenzio


def test_score_pdf_is_created(studio):
    tmp_path, samples, yaml_path = studio
    pdf = tmp_path / "out.pdf"
    engine_bridge.score_pdf(str(yaml_path), str(pdf), samples_dir=str(samples))
    assert pdf.exists() and pdf.stat().st_size > 0


def test_render_jobs_activates_parallel_path_without_changing_audio(tmp_path, monkeypatch):
    """`jobs` arriva fino all'engine e non cambia il suono.

    Il chunk-parallel dell'engine scatta solo sopra 1024 grani
    (DEFAULT_MIN_PARALLEL_GRAINS), quindi qui il documento e' denso apposta:
    density 1000 su 2s con distribution 0.5 da' ~1900 grani. L'engine
    garantisce identita' entro 1 LSB a 24 bit (cambia solo l'ordine delle
    somme float64).

    Che il path parallelo sia stato preso lo dice lo spy su ``chunk_grains``,
    non il confronto dell'audio: un bridge che perde ``jobs`` rende due volte
    in sequenza, e due render sequenziali coincidono comunque.
    """
    engine_bridge._ensure_engine_on_path()
    from pge.rendering import numpy_audio_renderer

    chunk_jobs = []
    chunk_grains = numpy_audio_renderer.chunk_grains

    def spy(items, n_chunks):
        chunk_jobs.append(n_chunks)
        return chunk_grains(items, n_chunks)

    monkeypatch.setattr(numpy_audio_renderer, "chunk_grains", spy)

    samples = tmp_path / "samples"
    samples.mkdir()
    sr = 44100
    t = np.arange(sr) / sr
    sf.write(str(samples / "test.wav"), 0.5 * np.sin(2 * np.pi * 220 * t), sr)

    doc = _minimal_doc("test.wav")
    # Senza seed esplicito l'engine ne estrae uno di sessione diverso a ogni
    # run: i due render non sarebbero confrontabili.
    doc["seed"] = 4242
    doc["streams"][0]["duration"] = 2
    doc["streams"][0]["density"] = 1000
    yaml_path = tmp_path / "denso.yml"
    with open(yaml_path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh)

    seq = engine_bridge.render(
        str(yaml_path), str(tmp_path / "seq.aif"),
        samples_dir=str(samples), jobs=1,
    )[0]
    assert chunk_jobs == []          # jobs=1: path sequenziale
    par = engine_bridge.render(
        str(yaml_path), str(tmp_path / "par.aif"),
        samples_dir=str(samples), jobs=4,
    )[0]
    assert chunk_jobs == [4]         # chunk path preso, con i job chiesti

    a, _ = sf.read(seq, always_2d=True)
    b, _ = sf.read(par, always_2d=True)
    assert a.shape == b.shape
    assert float(np.max(np.abs(a))) > 0.0
    assert float(np.max(np.abs(a - b))) <= 2.0 ** -23   # 1 LSB a 24 bit


def test_parameter_bounds_static_registry():
    """Senza output_sr: bounds statici del registry (comportamento storico)."""
    pb = engine_bridge.parameter_bounds()
    assert pb["grain_duration"].min_val == 0.001
    assert pb["density"].max_val is None  # tetto tolto nell'engine (#272)


def test_i_default_per_path_sono_quelli_dell_engine_sui_path_dello_stream():
    """Sugli stessi path di `parameter_schema_paths` (il pointer col suo
    prefisso), senza i segnaposto e senza i default `None`, che non sono un
    valore: `density` e il loop, se mancano, non valgono niente."""
    d = engine_bridge.parameter_path_defaults()
    assert set(d) <= set(engine_bridge.parameter_schema_paths())
    assert d["pointer.speed_ratio"] == engine_bridge.parameter_defaults()["speed_ratio"]
    assert "speed_ratio" not in d and "pointer.loop_start" not in d and "density" not in d
    assert None not in d.values()
    assert not any(p.startswith("_") or "._" in p for p in d)


def test_parameter_bounds_dynamic_output_sr():
    """Con output_sr: min di grain_duration = 1 campione (1/output_sr),
    come calcolato dall'engine per ogni render reale (issue #17)."""
    pb = engine_bridge.parameter_bounds(output_sr=48000)
    assert pb["grain_duration"].min_val == 1.0 / 48000
    # gli altri parametri restano statici
    assert pb["density"].min_val == 0.01


def _env(punti):
    engine_bridge._ensure_engine_on_path()
    from pge.envelopes.envelope import Envelope

    return Envelope(punti)


def test_la_spezzata_tiene_il_gradino_esatto():
    """Un `step` campionato fitto resterebbe una rampa ripidissima.

    Il salto e' due punti allo stesso tempo, come il `steps-post` della
    partitura; il segmento lineare che segue resta campionato.
    """
    sp = engine_bridge._spezzata(_env([[0, 1, "step"], [5, 4], [10, 1]]), 10.0, 20)
    assert sp[0] == (0.0, 1.0)
    assert sp[1] == (5.0, 1.0) and sp[2] == (5.0, 4.0)   # l'angolo, poi il salto
    assert sp[-1] == (10.0, 1.0)
    # La rampa dopo il gradino e' campionata, non due punti soli.
    assert len([p for p in sp if 5 < p[0] <= 10]) > 5


def test_la_spezzata_campiona_la_cubica_e_copre_lo_stream():
    """Una cubica non e' una retta fra i suoi breakpoint, e va guardata in mezzo.

    E fuori dai breakpoint la curva tiene il primo e l'ultimo valore, come fa
    `evaluate`: la spezzata arriva comunque a fine stream.
    """
    cub = engine_bridge._spezzata(_env([[0, 0, "cubic"], [4, 1]]), 8.0, 40)
    lin = engine_bridge._spezzata(_env([[0, 0], [4, 1]]), 8.0, 40)
    # A meta' segmento la S ci passa lo stesso (e' simmetrica): il confronto
    # va fatto a un quarto, dove la cubica e' ancora seduta sulla partenza.
    a = lambda sp, t0: [v for t, v in sp if abs(t - t0) < 1e-9][0]
    assert a(cub, 1.0) < a(lin, 1.0) / 1.5
    assert abs(a(cub, 2.0) - a(lin, 2.0)) < 1e-9
    assert cub[-1][0] == 8.0 and cub[-1][1] == 1.0   # tiene fino in fondo


def test_i_grani_escono_disegnabili(studio):
    """Le colonne parallele sono la geometria della partitura, indice compreso.

    Il grano sta dentro il suo tempo (x .. x+w) e dentro il sample sull'asse
    di lettura; l'indice di palette e' un indice vero, non un colore da
    interpretare.
    """
    _tmp, samples, yaml_path = studio
    grani = engine_bridge.stream_analysis(
        str(yaml_path), str(samples))["grani"]
    assert grani["n"] == grani["tot"] > 0     # pochi grani: nessuna decimazione
    assert grani["passo"] == 1
    n = grani["n"]
    assert all(len(grani[c]) == n for c in ("x", "w", "y", "h", "k"))
    assert max(grani["x"]) + max(grani["w"]) <= 1.5   # stream di 1 s
    assert all(0 <= y <= grani["sample_dur"] for y in grani["y"])
    # pitch 0 semitoni: lettura in avanti, altezza = durata del grano.
    assert all(h > 0 for h in grani["h"])
    assert all(0 <= k < len(grani["palette"]) for k in grani["k"])


def test_i_grani_si_decimano_sopra_il_tetto(studio):
    """Sopra il tetto si manda un grano ogni N, e si dice quanti erano."""
    _tmp, samples, yaml_path = studio
    from granstudies import engine_bridge as eb

    grani = eb._grani(
        eb.load_generator(str(yaml_path), samples_dir=str(samples)).streams[0],
        massimo=5)
    assert grani["n"] <= 5 and grani["tot"] > 5
    assert grani["passo"] == -(-grani["tot"] // 5)


# --- #89: il seed rende ripetibile il render, e il disegno la sua realizzazione --
# L'RNG dell'engine e' (seed, rng_group o stream_id, componente)
# (`shared/seeding.py`): senza un `seed:` scritto nel documento il Generator ne
# genera uno di sessione, quindi due render dello stesso file suonano diversi e
# le curve/i grani che il laboratorio disegna — calcolati ricaricando lo YAML
# (`_analisi` in serve.py) — sono un'altra estrazione. Il laboratorio scrive il
# seed: da qui in poi le tre cose coincidono. Portati da
# DMGiulioRomano/mare-nostrum#5 (5dbaece).

def _doc_stocastico(sample_name, seed=None):
    """Lo stesso stream minimale, ma con due sorgenti di casualita' vere: una
    strategia di voci stocastica e una banda sulla durata del grano."""
    doc = _minimal_doc(sample_name)
    st = doc["streams"][0]
    st["grain"]["duration_range"] = 0.02
    st["pointer"]["offset_range"] = 0.05
    st["voices"] = {"num_voices": 4,
                    "pitch": {"strategy": "stochastic", "unit": "semitones",
                              "pitch_range": 12}}
    if seed is not None:
        doc["seed"] = seed
    return doc


@pytest.fixture
def stocastico(tmp_path):
    """La fabbrica: scrive un documento per seed e torna il path."""
    samples = tmp_path / "samples"
    samples.mkdir()
    sr = 44100
    t = np.arange(sr) / sr
    sf.write(str(samples / "test.wav"), 0.5 * np.sin(2 * np.pi * 220 * t), sr)

    def scrivi(nome, seed=None):
        p = tmp_path / (nome + ".yml")
        with open(p, "w", encoding="utf-8") as fh:
            yaml.safe_dump(_doc_stocastico("test.wav", seed), fh)
        return p

    return tmp_path, samples, scrivi


def _realizzazione(path, samples):
    """Cosa il laboratorio disegnerebbe: le curve realizzate e i grani.

    Tutto e due da UN caricamento, come fa `_analisi`. Delle curve si guarda
    il tracciato e l'escursione vera (`pts`/`bp`/`min`/`max`): nei nomi e nei
    colori una realizzazione diversa non si vede, negli offset per-voce di
    una strategia stocastica si'.
    """
    a = engine_bridge.stream_analysis(str(path), str(samples))
    g = a["grani"]
    return ([{k: c[k] for k in ("nome", "min", "max", "pts", "bp")}
             for c in a["inviluppi"]],
            [g[c] for c in ("x", "w", "y", "h", "k")])


def test_due_render_dello_stesso_documento_sono_lo_stesso_audio(stocastico):
    """Il criterio della #89, misurato sui campioni e non sulla durata."""
    tmp_path, samples, scrivi = stocastico
    doc = scrivi("con-seed", seed=1441)
    onde = []
    for i in (1, 2):
        out = tmp_path / f"out{i}.aif"
        engine_bridge.render(str(doc), str(out), samples_dir=str(samples))
        dati, _sr = sf.read(str(out))
        onde.append(dati)
    assert onde[0].shape == onde[1].shape
    assert np.array_equal(onde[0], onde[1])
    assert float(np.max(np.abs(onde[0]))) > 0.0       # non due silenzi uguali


def test_col_seed_il_disegno_e_la_realizzazione_che_ha_suonato(stocastico):
    """Le curve realizzate e il piano dei grani vengono da un secondo
    caricamento dello YAML reso: col seed scritto ripescano le stesse sequenze,
    quindi descrivono l'audio e non un'altra estrazione."""
    tmp_path, samples, scrivi = stocastico
    doc = scrivi("con-seed", seed=1441)
    out = tmp_path / "out.aif"
    engine_bridge.render(str(doc), str(out), samples_dir=str(samples))
    curve, grani = _realizzazione(doc, samples)
    assert (curve, grani) == _realizzazione(doc, samples)
    # E non sono costanti: un altro seed e' un'altra realizzazione, e si vede
    # in tutte e due le meta' (le curve portano gli offset per-voce).
    altre, altri = _realizzazione(scrivi("altro", seed=7), samples)
    assert curve and grani
    assert curve != altre and grani != altri


def test_senza_seed_ogni_caricamento_e_un_altra_estrazione(stocastico):
    """Il difetto che la #89 chiude, e la ragione per cui il seed si scrive.

    Senza `seed:` il Generator ne genera uno da `time.time_ns()`, quindi due
    caricamenti dello stesso file danno due realizzazioni: l'audio reso e il
    disegno che lo accompagna non sono lo stesso pescaggio.
    """
    _tmp, samples, scrivi = stocastico
    doc = scrivi("senza-seed")
    assert _realizzazione(doc, samples) != _realizzazione(doc, samples)


def test_l_id_dello_stream_entra_nella_realizzazione(stocastico):
    """Perche' `stream_id` = nome del file non e' un'etichetta: e' l'altra
    meta' della derivazione, e `salva con nome` cambia il suono."""
    _tmp, samples, scrivi = stocastico
    a = scrivi("a", seed=1441)
    b = scrivi("b", seed=1441)
    with open(b) as fh:
        d = yaml.safe_load(fh)
    d["streams"][0]["stream_id"] = "b"
    with open(b, "w") as fh:
        yaml.safe_dump(d, fh)
    assert _realizzazione(a, samples) != _realizzazione(b, samples)


@pytest.mark.parametrize("dur", [0.5, 5.0])
def test_premessa_l_engine_rifiuta_le_frazioni_di_loop_fuori_bounds(tmp_path, dur):
    """Cio' che ``bounds._sample_fraction_bounds`` dice dell'engine: sotto
    ``loop_unit: normalized`` una frazione fuori bounds e' un errore, non un
    valore aggiustato, e ``loop_dur: 0`` lo e' su qualunque file (issue #106)."""
    sr = 8000
    sf.write(str(tmp_path / "test.wav"), np.zeros(int(dur * sr)), sr)
    yaml_path = tmp_path / "loop.yml"

    def carica(**pointer):
        doc = _minimal_doc("test.wav")
        doc["streams"][0]["pointer"] = {
            "loop_unit": "normalized", "loop_start": 0, **pointer}
        yaml_path.write_text(yaml.safe_dump(doc), encoding="utf-8")
        return engine_bridge.load_generator(
            str(yaml_path), samples_dir=str(tmp_path), log_dir=str(tmp_path))

    carica(loop_dur=0.1)
    engine_bridge._ensure_engine_on_path()
    from pge.shared.exceptions import ParameterBoundError

    for pointer in (
        {"loop_dur": 0},
        {"loop_dur": [[0, 0], [1, 0.5]]},
        {"loop_dur": -0.1},
        {"loop_dur": 1.5},
        {"loop_end": 1.5},
        {"loop_start": -0.1, "loop_dur": 0.5},
    ):
        with pytest.raises(ParameterBoundError):
            carica(**pointer)
    # 0.003 e' ammesso o no secondo il file: qui non si puo' decidere
    if dur * 0.003 >= 0.005:
        carica(loop_dur=0.003)
    else:
        with pytest.raises(ParameterBoundError):
            carica(loop_dur=0.003)
