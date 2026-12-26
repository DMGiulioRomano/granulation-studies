"""I nomi che YAML non legge come testo: ``1``, ``1.5``, ``on``, ``null``, una
data (#93, commento).

Un asse chiamato cosi' usciva come AttributeError nudo se non dichiarava
``path:``, e un ``let:`` misto copriva con un TypeError l'errore vero. Con
``path:`` il nome e' solo un'etichetta, e lo studio resta valido.
"""
import datetime

import pytest

from granstudies.document_let import apply_document_let
from granstudies.envelope_sweep import generate_envelope_variants
from granstudies.errors import SpecError
from granstudies.expr import eval_expr
from granstudies.stack import build_stack_stream
from granstudies.study_spec import parse_study_spec
from granstudies.sweep import generate_discrete_variants
from granstudies.versions import parse_version_axes
from granstudies.yaml_loc import loads

NOMI = (1, 1.5, True, None, datetime.date(2026, 1, 2))
nomi = pytest.mark.parametrize("nome", NOMI, ids=str)


def _doc(axes, **extra):
    return {"study_id": "s", "base": {"sample": "x.wav", "duration": 1},
            "axes": axes, **extra}


DENSITA = {"path": "density", "baseline": 10, "values": [5, 20]}
FILL = {"baseline": 1, "values": [2, 3]}


# --- l'asse senza path: -------------------------------------------------------


@nomi
@pytest.mark.parametrize("cfg", [
    {"baseline": 1, "values": [1, 2]}, {"values": [1, 2]},
], ids=["con baseline", "senza baseline"])
def test_asse_senza_path_e_spec_error(nome, cfg):
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_doc({nome: cfg}), "s")
    e = exc.value
    assert e.key == ("axes", nome)
    assert "path:" in e.hint and "virgolette" in e.hint


@pytest.mark.parametrize("scritto", ["1", "1.5", "on", "null", "2026-01-02"])
def test_l_errore_porta_la_riga_dell_asse(scritto):
    """La tabella delle righe indicizzava le chiavi come testo: ``1`` e ``on``
    non si ritrovavano, e l'errore usciva senza riga."""
    data, locs = loads(
        f"study_id: s\nbase: {{}}\naxes:\n  {scritto}: {{values: [1, 2]}}\n",
        source="study.yml",
    )
    with pytest.raises(SpecError) as exc:
        parse_study_spec(data, "s", locs=locs)
    assert exc.value.line == 4


@pytest.mark.parametrize("path", [1, None, True], ids=str)
def test_path_che_non_e_testo_e_spec_error(path):
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_doc({"d": {**DENSITA, "path": path}}), "s")
    assert exc.value.key == ("axes", "d", "path")


def test_fra_virgolette_il_nome_e_un_path():
    """Il primo rimedio: ``'1'`` e' testo, e l'errore dopo e' quello normale."""
    with pytest.raises(SpecError, match="nessun default engine per il path '1'"):
        parse_study_spec(_doc({"1": {"values": [1, 2]}}), "s")


# --- l'asse con path: resta valido --------------------------------------------


@nomi
def test_asse_con_path_resta_valido(nome):
    spec = parse_study_spec(_doc({nome: DENSITA}), "s")
    assert spec.axis(nome).path == "density"
    assert [v.name for v in generate_discrete_variants(spec)] == [
        f"o1__{nome}=5", f"o1__{nome}=20"]


@nomi
def test_asse_con_path_accanto_a_uno_testuale(nome):
    """Da solo passava; con un secondo asse lo sweep li ordinava per nome, e
    il confronto fra tipi diversi era un TypeError."""
    doc = _doc({nome: DENSITA, "fill_factor": FILL}, sweep={"mode": "both"},
               stack={})
    spec = parse_study_spec(doc, "s")
    varianti = generate_discrete_variants(spec)
    assert len(varianti) == len({v.name for v in varianti}) == 8
    assert [v.name for v in generate_envelope_variants(spec)] == [
        f"e1__{nome}", "e1__fill_factor", f"e2__{nome}__fill_factor"]
    assert build_stack_stream(spec)["density"]


# --- gli elenchi di nomi negli errori -----------------------------------------


@pytest.mark.parametrize("testo", ["zz*2", "len(zz)", "zz[0]"])
@nomi
def test_nome_ignoto_con_un_let_misto(nome, testo):
    with pytest.raises(ValueError, match="nome ignoto 'zz'") as exc:
        eval_expr(testo, {nome: 2, "b": 3})
    assert "b" in str(exc.value) and str(nome) in str(exc.value)


@nomi
@pytest.mark.parametrize("extra", [
    {"stack": {"zz": {"base": 1}}},
    {"stack": {"zz": {"base": 1}, 7: {"base": 1}}},
    {"sweep": {"orderings": [["zz", "fill_factor"]]}},
    {"sweep": {"orderings": [["zz", 7]]}},
], ids=["stack", "stack-misto", "orderings", "orderings-misto"])
def test_assi_sconosciuti_con_nomi_misti(nome, extra):
    with pytest.raises(SpecError, match="assi sconosciuti"):
        parse_study_spec(_doc({nome: DENSITA, "fill_factor": FILL}, **extra), "s")


def test_orderings_duplicati_con_nomi_misti():
    doc = _doc({1: DENSITA, "fill_factor": FILL},
               sweep={"orderings": [[1, "fill_factor", 1, "fill_factor"]]})
    with pytest.raises(SpecError, match="assi duplicati"):
        parse_study_spec(doc, "s")


@nomi
def test_manopole_ridichiarate_con_nomi_misti(nome):
    let = {nome: 2, "b": 3}
    spread = {"let": let, "over": {"base.pan": {"expr": "b"}}}
    for entry in ({"let": let}, {"spread": spread}):
        with pytest.raises(SpecError, match="ridichiara la manopola"):
            apply_document_let(_doc({}, let=let, streams={"a": entry}))
    with pytest.raises(SpecError, match="ridichiara la manopola di gruppo"):
        apply_document_let(_doc({}, streams={"a": {"let": let, "spread": spread}}))


def test_manopole_irrisolvibili_con_nomi_misti():
    let = {1: {"expr": "x"}, "b": {"expr": "y"}}
    with pytest.raises(SpecError, match="irrisolvibili"):
        apply_document_let(_doc({}, let=let))


@nomi
def test_versions_con_nomi_misti(nome):
    doc = _doc({}, versions={nome: {"values": [1]}, "v": {"values": [2]}})
    with pytest.raises(SpecError, match="non e' referenziata"):
        parse_version_axes(doc)
