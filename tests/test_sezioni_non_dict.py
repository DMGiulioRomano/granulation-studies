"""Una sezione dello ``study.yml`` che non e' un dict e' uno ``SpecError`` (#93).

Prima aveva due esiti, nessuno dei due un errore di validazione: un valore
falsy (``base: 0``) svuotava la sezione in silenzio, uno truthy (``base: 6``)
usciva come AttributeError nudo. Con ``streams:``, ``versions:`` e
``percorso:`` il documento cadeva anche prima di arrivare a
``parse_study_spec``, quindi qui si prova la CLI oltre al parse.
"""
import copy
import os

import pytest
import yaml

from granstudies import __main__ as cli
from granstudies.errors import SpecError
from granstudies.study_spec import parse_study_spec, resolve_streams
from granstudies.yaml_loc import loads

SEZIONI = (
    "base", "axes", "sweep", "stack", "versions", "percorso", "let",
    "streams", "spread", "gain_compensation",
)
NON_DICT = (0, False, "", [], 6, "x", [1])


def _doc(**extra):
    doc = {
        "study_id": "s",
        "base": {"sample": "x.wav", "duration": 1, "volume": -6},
        "axes": {"density": {"baseline": 10, "values": [5, 10]}},
    }
    doc.update(extra)
    return doc


def _multi():
    """Uno studio con tutti e quattro i processi e uno stream con override."""
    return _doc(
        sweep={"orders": [1]},
        stack={},
        versions={"v": {"values": [-6, -9]}, "duration": 1},
        percorso={"onset": {"values": [0, 1]}, "v": -6},
        streams={"a": {"base": {"volume": {"expr": "v", "let": {"v": -6}}}}},
    )


def _cli(tmp_path, monkeypatch, doc, *args):
    sdir = tmp_path / "studies" / "s"
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "study.yml").write_text(yaml.safe_dump(doc, sort_keys=False))
    monkeypatch.setattr(cli, "study_dir", lambda s: str(tmp_path / "studies" / s))
    monkeypatch.setattr(cli, "gen_dir", lambda s: str(tmp_path / "generated" / s))
    monkeypatch.setenv("GRANSTUDIES_DEBUG", "1")   # gli errori escono come sono
    monkeypatch.delenv("COMBO", raising=False)
    return cli.main([*args, "s"])


# --- la guardia all'ingresso del parse ---------------------------------------


@pytest.mark.parametrize("valore", NON_DICT, ids=repr)
@pytest.mark.parametrize("sezione", SEZIONI)
def test_sezione_non_dict_e_spec_error(sezione, valore):
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_doc(**{sezione: valore}), "s")
    e = exc.value
    assert e.key == (sezione,)
    assert repr(valore) in e.msg
    assert e.hint


@pytest.mark.parametrize("sezione", [s for s in SEZIONI if s != "axes"])
def test_sezione_vuota_resta_valida(sezione):
    """``null`` e' la sezione lasciata vuota: vale come se non ci fosse."""
    spec = parse_study_spec(_doc(**{sezione: None}), "s")
    assert spec.axis("density").values == [5, 10]


def test_axes_vuoto_tiene_il_suo_errore():
    with pytest.raises(SpecError, match="almeno un asse"):
        parse_study_spec(_doc(axes=None), "s")


def test_l_errore_porta_la_riga_della_sezione():
    data, locs = loads(
        "study_id: s\naxes:\n  density: {baseline: 10, values: [5]}\nbase: 0\n",
        source="study.yml",
    )
    with pytest.raises(SpecError) as exc:
        parse_study_spec(data, "s", locs=locs)
    assert (exc.value.line, exc.value.source) == (4, "study.yml")


# --- base.grain si', base.pointer no -----------------------------------------


@pytest.mark.parametrize("valore", NON_DICT, ids=repr)
def test_base_grain_non_dict_e_spec_error(valore):
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_doc(base={"sample": "x.wav", "grain": valore}), "s")
    assert exc.value.key == ("base", "grain")
    assert exc.value.hint


def test_base_grain_vuoto_resta_valido():
    parse_study_spec(_doc(base={"sample": "x.wav", "grain": None}), "s")


@pytest.mark.parametrize("valore", ["", [], "hanning", [1, 2]], ids=repr)
def test_base_pointer_resta_fuori(valore):
    """Questi il motore li accetta (in silenzio): non si rifiutano qui."""
    spec = parse_study_spec(_doc(base={"sample": "x.wav", "pointer": valore}), "s")
    assert spec.base["pointer"] == valore


@pytest.mark.parametrize("valore", NON_DICT, ids=repr)
def test_il_motore_rifiuta_un_grain_non_dict(tmp_path, valore):
    """La ragione per cui la guardia scende a ``grain``: se un giorno il motore
    ne accettasse uno, questo test lo direbbe."""
    sf = pytest.importorskip("soundfile")
    pytest.importorskip("numpy")
    from granstudies.engine_bridge import load_generator

    sf.write(str(tmp_path / "x.wav"), [0.0] * 4800, 48000)
    stream = {"stream_id": "a", "onset": 0, "duration": 0.2, "sample": "x.wav",
              "density": 10, "volume": -6}

    def carica(**extra):
        p = tmp_path / "doc.yml"
        p.write_text(yaml.safe_dump({"seed": 1, "streams": [{**stream, **extra}]}))
        return load_generator(str(p), samples_dir=str(tmp_path), log_dir=str(tmp_path))

    try:
        carica(grain={"duration": 0.05})      # il documento, col dict, e' buono
    except (ImportError, RuntimeError) as e:
        pytest.skip(f"engine assente: {e}")
    with pytest.raises((AttributeError, TypeError)):
        carica(grain=valore)


# --- gli override di stream --------------------------------------------------


@pytest.mark.parametrize("valore", NON_DICT, ids=repr)
@pytest.mark.parametrize("sezione", ["base", "axes", "sweep", "stack", "let", "spread"])
def test_sezione_non_dict_in_uno_stream(tmp_path, monkeypatch, sezione, valore):
    doc = _doc(sweep={"orders": [1]}, streams={"a": {}, "b": {sezione: valore}})
    with pytest.raises(SpecError) as exc:
        _cli(tmp_path, monkeypatch, doc, "sweep")
    assert (exc.value.stream, exc.value.key) == ("b", (sezione,))
    testo = (tmp_path / "studies" / "s" / "study.yml").read_text().splitlines()
    assert testo[exc.value.line - 1].strip().startswith(f"{sezione}:")


@pytest.mark.parametrize("comando", ["sweep", "stack", "graph"])
@pytest.mark.parametrize("valore", NON_DICT, ids=repr)
def test_uno_stream_non_dict_e_spec_error(tmp_path, monkeypatch, comando, valore):
    """``a: 0`` passava in silenzio (lo stream usciva col ``base:`` del
    documento), ``a: 6`` era un AttributeError."""
    doc = _doc(sweep={"orders": [1]}, stack={}, streams={"b": {}, "a": valore})
    with pytest.raises(SpecError) as exc:
        _cli(tmp_path, monkeypatch, doc, comando)
    assert exc.value.key == ("streams", "a")
    testo = (tmp_path / "studies" / "s" / "study.yml").read_text().splitlines()
    assert testo[exc.value.line - 1].strip().startswith("a:")


@pytest.mark.parametrize("nome", [1, 1.5, True, None], ids=repr)
def test_uno_stream_non_dict_col_nome_non_testuale(tmp_path, monkeypatch, nome):
    """YAML legge ``1:`` come numero e ``on:`` come booleano."""
    doc = _doc(sweep={"orders": [1]}, streams={"a": {}, nome: 6})
    with pytest.raises(SpecError) as exc:
        _cli(tmp_path, monkeypatch, doc, "sweep")
    assert exc.value.key == ("streams", nome)
    assert f"'streams.{nome}'" in exc.value.msg
    assert exc.value.line is not None


def test_un_valore_lungo_si_taglia_nel_messaggio():
    """``streams:`` scritto come lista, nella forma dei documenti dell'engine."""
    lista = [{"stream_id": f"s{i}", "volume": -3} for i in range(40)]
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_doc(streams=lista), "s")
    assert "trovato [{'stream_id': 's0'" in exc.value.msg
    assert len(exc.value.msg) < 200


def test_uno_stream_vuoto_resta_valido():
    """``a:`` senza niente e' lo stream che prende tutto dal documento."""
    specs = resolve_streams(_doc(streams={"a": None, "b": {}}), "s")
    assert [s.stream_id for s in specs] == ["a", "b"]


def test_lo_spread_non_copre_un_base_non_dict(tmp_path, monkeypatch):
    """``over: {base.pan: ...}`` ricreava il blocco, e il ``base: 0`` spariva."""
    doc = _doc(stack={}, streams={"a": {
        "base": 0, "spread": {"over": {"base.pan": {"values": [-10, 10]}}}}})
    with pytest.raises(SpecError) as exc:
        _cli(tmp_path, monkeypatch, doc, "stack")
    assert (exc.value.stream, exc.value.key) == ("a", ("base",))


def test_sweep_vuoto_con_gli_stream():
    """``sweep:`` vuoto e' valido senza ``streams:``; con, era un TypeError."""
    doc = _doc(sweep=None, streams={"a": {}, "b": {"sweep": None}})
    prima = copy.deepcopy(doc)
    specs = resolve_streams(doc, "s")
    assert [s.stream_id for s in specs] == ["a", "b"]
    assert [s.orders for s in specs] == [[1], [1]]
    assert doc == prima


# --- la CLI: il documento cade prima del parse --------------------------------


@pytest.mark.parametrize("comando", ["sweep", "stack", "versions", "percorso", "graph"])
@pytest.mark.parametrize("sezione", SEZIONI)
def test_ogni_comando_da_lo_stesso_errore(tmp_path, monkeypatch, comando, sezione):
    for valore in (0, 6):
        doc = {**_multi(), sezione: valore}
        with pytest.raises(SpecError) as exc:
            _cli(tmp_path, monkeypatch, doc, comando)
        assert exc.value.key == (sezione,)
        assert exc.value.line is not None
    assert not os.path.exists(tmp_path / "generated")


def test_il_blocco_d_errore_e_leggibile(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GRANSTUDIES_DEBUG", raising=False)
    monkeypatch.delenv("COMBO", raising=False)
    sdir = tmp_path / "studies" / "s"
    sdir.mkdir(parents=True)
    (sdir / "study.yml").write_text(yaml.safe_dump({**_multi(), "base": 6}))
    monkeypatch.setattr(cli, "study_dir", lambda s: str(tmp_path / "studies" / s))
    assert cli.main(["sweep", "s"]) == 2
    err = capsys.readouterr().err
    assert "(base)" in err and "problema:" in err and "rimedio:" in err
