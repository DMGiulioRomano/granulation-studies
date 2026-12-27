"""Le espressioni scritte con la chiave puntata ricevono le manopole (#111).

``over.base.pan.expr: "k * i"`` e ``over: {base.pan: {expr: "k * i"}}`` sono la
stessa cosa. L'iniezione cerca i nodi con una chiave ``expr``, e le chiavi
puntate si aprivano dopo: la forma puntata restava senza manopole. Il criterio
di quasi tutti i test e' uno: il documento generato e' quello della forma
annidata.
"""
import copy

import pytest

from granstudies import yaml_loc
from granstudies.document_let import apply_document_let
from granstudies.errors import SpecError
from granstudies.percorso import generate_percorso_document
from granstudies.stack import build_stack_stream
from granstudies.study_spec import resolve_streams
from granstudies.versions import generate_versions_document

TESTA = """
study_id: t
base: {onset: 0, duration: 6, sample: c.wav}
axes: {density: {baseline: 20, base: 20, range: 1}}
stack: {density: {base: 1, range: 2}}
"""

# {riga della tabella: (corpo dello stream puntato, lo stesso annidato)}
FORME = {
    "over puntato intero": (
        'spread: {n: 2, over.base.pan.expr: "k * i"}',
        'spread: {n: 2, over: {base.pan: {expr: "k * i"}}}',
    ),
    "path puntato dentro over": (
        'spread: {n: 2, over: {base.pan.expr: "k * i"}}',
        'spread: {n: 2, over: {base.pan: {expr: "k * i"}}}',
    ),
    "base puntata nello stream": (
        'base.pan.expr: "k"',
        'base: {pan: {expr: "k"}}',
    ),
    "chiave puntata dentro base": (
        'base: {pan.expr: "k"}',
        'base: {pan: {expr: "k"}}',
    ),
    "asse puntato": (
        'axes.density.base.expr: "k * 20"',
        'axes: {density: {base: {expr: "k * 20"}}}',
    ),
    # generava gia': resta cosi'
    "over puntato fino al path": (
        'spread: {n: 2, over.base.pan: {expr: "k * i"}}',
        'spread: {n: 2, over: {base.pan: {expr: "k * i"}}}',
    ),
    # il nome dell'asse e' a sua volta puntato
    "asse dal nome puntato": (
        'axes.grain.duration: {baseline: 0.05, range: 0, n: 3}\n'
        '    axes.grain.duration.base.expr: "k * 0.01"',
        'axes: {grain.duration: '
        '{baseline: 0.05, range: 0, n: 3, base: {expr: "k * 0.01"}}}',
    ),
    "asse puntato dentro over": (
        'spread: {n: 2, over.axes.density.base.expr: "k * 10 + i"}',
        'spread: {n: 2, over: {axes.density.base: {expr: "k * 10 + i"}}}',
    ),
}
forme = pytest.mark.parametrize(
    "puntata, annidata", list(FORME.values()), ids=list(FORME)
)


def _load(corpo, testa=""):
    testo = f"{TESTA}{testa}\nstreams:\n  g:\n    {corpo}\n"
    return yaml_loc.loads(testo, source="study.yml")


def _stack(corpo, testa=""):
    data, locs = _load(corpo, testa)
    specs = resolve_streams(apply_document_let(data, locs), locs=locs)
    return [build_stack_stream(s) for s in specs]


# --- la tabella della issue --------------------------------------------------

@forme
def test_manopola_di_documento(puntata, annidata):
    assert _stack(puntata, "let: {k: 2}") == _stack(annidata, "let: {k: 2}")


@forme
def test_manopola_di_gruppo(puntata, annidata):
    let = "let: {k: 2}\n    "
    assert _stack(let + puntata) == _stack(let + annidata)


@forme
def test_versions_con_la_manopola_a_riposo(puntata, annidata):
    testa = "let: {k: 1}\nversions: {k: {values: [1, 2]}, duration: 6}"

    def genera(corpo):
        return generate_versions_document(
            apply_document_let(_load(corpo, testa)[0]), samples_dir=None)

    doc = genera(puntata)
    assert doc == genera(annidata)
    meta = len(doc["streams"]) // 2
    senza_id = [
        {c: v for c, v in s.items() if c not in ("stream_id", "onset")}
        for s in doc["streams"]
    ]
    assert senza_id[:meta] != senza_id[meta:]     # la versione si muove


@forme
def test_percorso_con_la_manopola_a_riposo(puntata, annidata):
    # la manopola qui si chiama ``m``: ``k`` e' una chiave riservata di percorso
    testa = "let: {m: 1}\npercorso: {onset: {values: [0, 10]}, m: {base: [[0, 1], [1, 2]]}}"
    puntata, annidata = puntata.replace("k", "m"), annidata.replace("k", "m")

    def genera(corpo):
        return generate_percorso_document(
            apply_document_let(_load(corpo, testa)[0]), samples_dir=None)

    assert genera(puntata) == genera(annidata)


def test_let_di_gruppo_senza_passare_dal_let_di_documento():
    """``resolve_streams`` risolve i ``let:`` di gruppo da sola."""
    data, _ = _load('let: {k: 2}\n    base.pan.expr: "k"')
    (spec,) = resolve_streams(data)
    assert build_stack_stream(spec)["pan"] == 2


def test_spread_globale():
    streams = "streams: {g: {spread: {n: 2}}}"

    def genera(spread):
        data = yaml_loc.loads(f"{TESTA}let: {{k: 2}}\n{spread}\n{streams}")[0]
        return [build_stack_stream(s)
                for s in resolve_streams(apply_document_let(data))]

    assert genera('spread: {over.base.pan.expr: "k * i"}') == genera(
        'spread: {over: {base.pan: {expr: "k * i"}}}')


# --- i frammenti sullo stesso path si fondono, e la manopola vince ------------

@pytest.mark.parametrize("corpo", [
    'base: {pan: {let: {k: 9, j: 5}}}\n    base.pan.expr: "k + j"',
    'base.pan.expr: "k + j"\n    base: {pan: {let: {k: 9, j: 5}}}',
    'base.pan.expr: "k + j"\n    base.pan.let: {k: 9, j: 5}',
    'base.pan.expr: "k + j"\n    base.pan.let.k: 9\n    base.pan.let.j: 5',
    'base: {pan.expr: "k + j"}\n    base.pan: {let: {k: 9, j: 5}}',
])
def test_la_manopola_ombreggia_il_default_scritto_a_parte(corpo):
    """Come nell'annidata: ``{expr: "k + j", let: {k: 9, j: 5}}`` con k=2."""
    assert _stack(corpo, "let: {k: 2}")[0]["pan"] == 7


@pytest.mark.parametrize("corpo", [
    'spread: {n: 2, over.base.pan.expr: "k + j + i", '
    'over.base.pan: {let: {k: 9, j: 5}}}',
    'spread: {n: 2, over.base.pan.expr: "k + j + i", '
    'over: {base.pan: {let: {k: 9, j: 5}}}}',
])
def test_lo_stesso_dentro_over(corpo):
    assert [s["pan"] for s in _stack(corpo, "let: {k: 2}")] == [7, 8]


def test_fra_due_espressioni_vince_ancora_l_ultima():
    corpo = 'base.pan.expr: "k"\n    base: {pan: {expr: "k * 10"}}'
    assert _stack(corpo, "let: {k: 2}")[0]["pan"] == 20
    corpo = 'base: {pan: {expr: "k * 10"}}\n    base.pan.expr: "k"'
    assert _stack(corpo, "let: {k: 2}")[0]["pan"] == 2


def test_espressione_nel_let_di_un_altra():
    corpo = 'base.pan.expr: "j + 1"\n    base.pan.let.j.expr: "k * 3"'
    assert _stack(corpo, "let: {k: 2}")[0]["pan"] == 7


def test_over_scrive_ancora_nel_let_dell_espressione():
    """``over`` arriva dopo e vince, qualunque sia la forma dell'espressione."""
    corpo = (
        'base: {pan: {let: {j: 1}}}\n    base.pan.expr: "k + j"\n'
        "    spread: {over: {base.pan.let.j: {values: [10, 20]}}}"
    )
    assert [s["pan"] for s in _stack(corpo, "let: {k: 2}")] == [12, 22]


# --- cio' che non cambia ------------------------------------------------------

def test_senza_chiavi_puntate_su_expr_il_documento_non_si_tocca():
    from granstudies.study_spec import open_expr_keys

    data, _ = _load(
        'base.pan: 5\n    axes.density.base: {expr: "3"}\n'
        '    spread: {n: 2, over: {axes.density.base: {expr: "i + 1"}}}')
    assert open_expr_keys(data) is data


def test_le_altre_chiavi_puntate_restano_com_erano():
    from granstudies.study_spec import open_expr_keys

    data, _ = _load(
        'base.volume: -3\n    axes.density.range: 4\n    base.pan.expr: "3"')
    prima = copy.deepcopy(data)
    assert open_expr_keys(data)["streams"]["g"] == {
        "base.volume": -3,
        "axes.density.range": 4,
        "base": {"pan": {"expr": "3"}},
    }
    assert data == prima                       # l'originale non si tocca


@pytest.mark.parametrize("corpo", [
    'spread: {n.expr: "k", over: {base.pan: {expr: "k * i"}}}',
    'spread: {n: 2, let: {j.expr: "i"}, over: {base.pan: {expr: "k * i"}}}',
])
def test_nessuna_sintassi_nuova(corpo):
    """Dentro ``spread:`` le chiavi puntate valgono solo per ``over``."""
    with pytest.raises(SpecError):
        _stack(corpo, "let: {k: 2}")


# --- gli errori indicano la riga giusta ---------------------------------------

def _errore(corpo, testa):
    with pytest.raises(SpecError) as info:
        _stack(corpo, testa)
    return info.value


@forme
def test_manopola_non_letta_indica_la_sua_riga(puntata, annidata):
    testa = "let:\n  k: 2\n  altra: 3"
    e = _errore(puntata, testa)
    assert "'altra'" in e.msg
    assert e.line == _errore(annidata, testa).line == 8


def test_le_guardie_leggono_le_chiavi_come_sono_scritte():
    """Il controllo sui corredi gira sul documento grezzo, prima di aprire le
    chiavi: cosi' il path e' quello del file e la riga c'e'."""
    corpo = (
        'base.volume.expr: "k"\n'
        "    base.pan:\n"
        '      expr: "r[0] + k"\n'
        "      let:\n"
        "        r: {list: {ramp: {start: 0, stop: 2, step: 1}}}"
    )
    e = _errore(corpo, "let: {k: 2}")
    assert "generato" in e.msg
    assert e.line == 13


def test_chiave_ambigua_dice_lo_stream():
    data = yaml_loc.loads(
        "study_id: t\nlet: {k: 2}\n"
        "axes: {grain: {base: 1}, grain.duration: {base: 1}}\n"
        'streams: {g: {axes.grain.duration.base.expr: "k"}}\n')[0]
    with pytest.raises(SpecError, match="ambigua") as info:
        apply_document_let(data)
    assert info.value.stream == "g"
