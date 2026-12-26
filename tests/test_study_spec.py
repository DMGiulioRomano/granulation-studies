import pytest

from granstudies.errors import SpecError
from granstudies.study_spec import parse_study_spec, resolve_streams


def _spec_dict():
    return {
        "study_id": "s",
        "base": {"density": 20, "volume": -6},
        "axes": {
            "a": {"path": "density", "baseline": 20, "values": [5, 50]},
            "b": {"path": "volume", "baseline": -6, "values": [-12, -3]},
        },
        "sweep": {"orders": [0, 1, 2]},
    }


def test_parse_basic():
    spec = parse_study_spec(_spec_dict())
    assert spec.study_id == "s"
    assert [ax.name for ax in spec.axes] == ["a", "b"]
    assert spec.orders == [0, 1, 2]
    assert spec.axis("a").path == "density"


def test_orders_default_is_all_orders():
    d = _spec_dict()
    del d["sweep"]
    spec = parse_study_spec(d)
    assert spec.orders == [1, 2]


def test_validate_rejects_order_too_high():
    d = _spec_dict()
    d["sweep"]["orders"] = [3]  # solo 2 assi
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_validate_rejects_value_out_of_bounds():
    d = _spec_dict()
    d["axes"]["a"]["values"] = [5, 0]  # sotto density min (0.01)
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_axis_ramp_generates_values():
    d = _spec_dict()
    d["axes"]["b"] = {
        "path": "volume",
        "baseline": -6,
        "ramp": {"start": -12, "stop": -6, "step": 3},
    }
    spec = parse_study_spec(d)
    assert spec.axis("b").values == [-12, -9, -6]


def test_axis_rejects_both_values_and_ramp():
    d = _spec_dict()
    d["axes"]["a"]["ramp"] = {"start": 5, "stop": 50, "step": 5}  # gia' ha values
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_stream_ramp_override_replaces_inherited_values():
    # Uno stream che sceglie 'ramp' su un asse che nella base ha 'values':
    # il generatore dell'override rimpiazza quello ereditato (niente collisione).
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {"grain_duration": {"path": "grain.duration", "values": [0.001, 0.01]}},
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {
            "prova": {
                "axes": {
                    "grain_duration": {"ramp": {"start": 0.003, "stop": 0.005, "step": 0.00025}}
                }
            }
        },
    }
    spec = resolve_streams(data)[0]
    assert spec.axis("grain_duration").values == [
        0.003, 0.00325, 0.0035, 0.00375, 0.004, 0.00425, 0.0045, 0.00475, 0.005,
    ]


def test_stream_override_on_dotted_axis_key_stays_literal():
    # Un asse con chiave dotted ('grain.duration', senza 'path') deve poter
    # essere overridato da uno stream in forma annidata: la chiave figlia
    # diretta di 'axes:' e' un nome d'asse letterale, non va spezzata
    # dall'espansione puntata.
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {"grain.duration": {"values": [0.001, 0.01]}},
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {
            "prova": {"axes": {"grain.duration": {"values": [0.003, 0.005]}}}
        },
    }
    spec = resolve_streams(data)[0]
    assert spec.axis("grain.duration").values == [0.003, 0.005]
    assert [ax.name for ax in spec.axes] == ["grain.duration"]


def test_fully_dotted_override_reaches_dotted_axis():
    # Forma tutta-puntata su un asse dotted dichiarato: il confine del nome
    # d'asse si risolve col longest-match sugli assi del documento base.
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {"grain.duration": {"values": [0.001, 0.01]}},
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {"prova": {"axes.grain.duration.values": [0.003, 0.005]}},
    }
    spec = resolve_streams(data)[0]
    assert spec.axis("grain.duration").values == [0.003, 0.005]
    assert [ax.name for ax in spec.axes] == ["grain.duration"]


def test_fully_dotted_override_new_axis_via_engine_registry():
    # Asse non dichiarato nella base: il confine si risolve sul registro
    # parametri engine ('grain.duration' e' un path noto), quindi l'override
    # introduce l'asse dotted invece di un asse fantasma 'grain'.
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {"density": {"baseline": 20, "values": [5, 50]}},
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {"prova": {"axes.grain.duration.values": [0.003, 0.005]}},
    }
    spec = resolve_streams(data)[0]
    assert spec.axis("grain.duration").values == [0.003, 0.005]
    assert sorted(ax.name for ax in spec.axes) == ["density", "grain.duration"]


def test_fully_dotted_override_ambiguous_axis_raises():
    # Due assi dichiarati con prefisso comune ('grain' alias + 'grain.duration'):
    # la forma tutta-puntata e' indecidibile -> errore esplicito, mai scelta
    # silenziosa.
    from granstudies.errors import SpecError

    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {
            "grain": {"path": "density", "baseline": 20, "values": [5, 50]},
            "grain.duration": {"values": [0.001, 0.01]},
        },
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {"prova": {"axes.grain.duration.values": [0.003, 0.005]}},
    }
    with pytest.raises(SpecError) as exc:
        resolve_streams(data)
    assert exc.value.stream == "prova"
    assert "annidata" in (exc.value.hint or "")


def test_dotted_child_key_inside_axes_block_finds_boundary():
    # Chiave dotted come figlia diretta di 'axes:': il confine si risolve
    # anche li' (asse 'density' dichiarato + resto 'baseline' annidato).
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {"density": {"baseline": 20, "values": [5, 50]}},
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {"prova": {"axes": {"density.baseline": 30}}},
    }
    spec = resolve_streams(data)[0]
    assert spec.axis("density").baseline == 30


def test_fully_dotted_override_reaches_dotted_axis_in_stack():
    # Forma tutta-puntata sotto 'stack.': stesso longest-match degli assi.
    from granstudies.study_spec import _expand_dotted_keys

    out = _expand_dotted_keys(
        {"stack.grain.duration.seed": 7},
        axis_names=frozenset({"grain.duration"}),
    )
    assert out == {"stack": {"grain.duration": {"seed": 7}}}


def test_stream_ramp_partial_override_merges_fields():
    # Stesso marcatore (ramp su ramp): l'override parziale fonde i campi,
    # start/stop restano dalla base. Semantica merge (decisa esplicitamente).
    from granstudies.errors import SpecError  # noqa: F401  (import locale, coerente col file)

    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {"density": {"path": "density", "baseline": 20,
                             "ramp": {"start": 1, "stop": 10, "step": 5}}},
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {"prova": {"axes": {"density": {"ramp": {"step": 1}}}}},
    }
    spec = resolve_streams(data)[0]
    assert spec.axis("density").values == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


def test_stream_ramp_incomplete_override_raises_spec_error():
    # L'override cambia marcatore (values -> ramp) ma il ramp e' parziale:
    # _replace_generators butta i values, resta un ramp senza start/stop.
    # Deve dare SpecError (non TypeError) con lo stream valorizzato.
    from granstudies.errors import SpecError

    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {"grain_duration": {"path": "grain.duration", "values": [0.001, 0.01]}},
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {"prova": {"axes": {"grain_duration": {"ramp": {"step": 0.00025}}}}},
    }
    with pytest.raises(SpecError) as exc:
        resolve_streams(data)
    e = exc.value
    assert e.axis == "grain_duration"
    assert e.stream == "prova"
    assert "ramp" in e.msg and "start" in e.msg
    assert e.hint


def test_sweep_combine_removed_raises_with_migration_hint():
    # combine: parallel non esiste piu': l'accoppiamento degli assi vive nel
    # processo stack (stessa X, stesso n). Errore chiaro, non silenzio.
    d = _spec_dict()
    d["sweep"]["combine"] = "parallel"
    with pytest.raises(ValueError, match="stack"):
        parse_study_spec(d)


def test_validate_rejects_empty_axes():
    with pytest.raises(ValueError):
        parse_study_spec({"axes": {}})


# --- single source of truth: baseline opzionale --------------------------------

def test_dotted_axis_key_derives_path():
    # Chiave asse in dot-notation senza 'path': il path e' la chiave stessa.
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},
            "axes": {
                "density": {"baseline": 20, "values": [5, 50]},
                "grain.duration": {"baseline": 0.05, "values": [0.01, 0.2]},
            },
            "sweep": {"orders": [1, 2]},
        }
    )
    assert spec.axis("density").path == "density"
    assert spec.axis("grain.duration").path == "grain.duration"


def test_explicit_path_still_wins_as_alias():
    spec = parse_study_spec(_spec_dict())
    assert spec.axis("a").path == "density"
    assert spec.axis("b").path == "volume"


def test_dotted_key_without_baseline_resolves_engine_default():
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},
            "axes": {
                "grain.duration": {"values": [0.01, 0.2]},
            },
            "sweep": {"orders": [1]},
        }
    )
    assert spec.axis("grain.duration").baseline == 0.05


def test_baseline_omitted_resolves_engine_default():
    # grain.duration ha default engine 0.05: omettere baseline lo risolve.
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},
            "axes": {
                "grain_duration": {"path": "grain.duration", "values": [0.01, 0.2]},
            },
            "sweep": {"orders": [1]},
        }
    )
    assert spec.axis("grain_duration").baseline == 0.05


def test_baseline_omitted_distribution_resolves_default():
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},
            "axes": {
                "distribution": {"path": "distribution", "values": [0.0, 1.0]},
            },
            "sweep": {"orders": [1]},
        }
    )
    assert spec.axis("distribution").baseline == 0.0


def test_density_without_baseline_raises():
    # density ha default=None nello schema: baseline obbligatorio.
    with pytest.raises(ValueError):
        parse_study_spec(
            {
                "study_id": "s",
                "base": {"sample": "x.wav"},
                "axes": {"density": {"path": "density", "values": [5, 50]}},
                "sweep": {"orders": [1]},
            }
        )


def test_pitch_without_baseline_raises():
    # pitch.* e' unit-driven (schema vuoto): baseline obbligatorio.
    with pytest.raises(ValueError):
        parse_study_spec(
            {
                "study_id": "s",
                "base": {"sample": "x.wav"},
                "axes": {"pitch": {"path": "pitch.semitones", "values": [-12, 0, 7]}},
                "sweep": {"orders": [1]},
            }
        )


def test_explicit_baseline_still_accepted():
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},
            "axes": {"density": {"path": "density", "baseline": 20, "values": [5, 50]}},
            "sweep": {"orders": [1]},
        }
    )
    assert spec.axis("density").baseline == 20


def test_base_duration_absent_does_not_raise():
    # base.duration e' opzionale (calcolata per gli envelope).
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},  # niente duration
            "axes": {"density": {"path": "density", "baseline": 20, "values": [5, 50]}},
            "sweep": {"orders": [1]},
        }
    )
    assert "duration" not in spec.base


# --- timing envelope + sweep.mode ----------------------------------------------

def test_plateau_and_transition_read_from_sweep():
    # Invariante: axes conosce solo Y; il timing (X) appartiene al processo sweep.
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},
            "axes": {
                "density": {"path": "density", "baseline": 20, "values": [5, 50]},
            },
            "sweep": {"orders": [1], "plateau": 3, "transition": 2},
        }
    )
    assert spec.plateau == 3
    assert spec.transition == 2


def test_plateau_in_axes_raises_with_migration_hint():
    # plateau/transition non vivono piu' in axes: errore chiaro, non un asse rotto.
    with pytest.raises(ValueError, match="sweep"):
        parse_study_spec(
            {
                "study_id": "s",
                "base": {"sample": "x.wav"},
                "axes": {
                    "plateau": 7,
                    "density": {"path": "density", "baseline": 20, "values": [5, 50]},
                },
                "sweep": {"orders": [1]},
            }
        )


def test_sweep_mode_accepts_envelope_discrete_both():
    for mode in ("envelope", "discrete", "both"):
        spec = parse_study_spec(
            {
                "study_id": "s",
                "base": {"sample": "x.wav"},
                "axes": {"density": {"path": "density", "baseline": 20, "values": [5, 50]}},
                "sweep": {"orders": [1], "mode": mode},
            }
        )
        assert spec.mode == mode


def test_sweep_mode_defaults_to_discrete():
    spec = parse_study_spec(
        {
            "study_id": "s",
            "base": {"sample": "x.wav"},
            "axes": {"density": {"path": "density", "baseline": 20, "values": [5, 50]}},
            "sweep": {"orders": [1]},
        }
    )
    assert spec.mode == "discrete"


# --- blocco stack: (X per-asse) + modello seed -----------------------------------

def _stack_dict():
    return {
        "study_id": "s",
        "base": {"sample": "x.wav", "duration": 30},
        "axes": {
            "seed": 1988,
            "density": {
                "path": "density",
                "baseline": 20,
                # banda piatta senza n: la X-walk possiede il conteggio.
                "base": [[0, 10], [1, 2]],
                "range": [[0, 10], [1, 3]],
                "interpolation": "cubic",
            },
            "grain_duration": {
                "path": "grain.duration",
                "ramp": {"start": 0.001, "stop": 0.002, "step": 0.0005},
            },
        },
        "stack": {
            "seed": 42,
            "density": {"base": [[0, 3], [1, 10]], "range": 1},
        },
    }


def test_stack_block_parsed_per_axis():
    spec = parse_study_spec(_stack_dict())
    assert spec.stack is not None
    assert "density" in spec.stack
    assert "seed" not in spec.stack            # chiave riservata, non un asse
    assert spec.stack_seed == 42
    assert spec.axes_seed == 1988


def test_axes_seed_is_not_an_axis():
    spec = parse_study_spec(_stack_dict())
    assert [ax.name for ax in spec.axes] == ["density", "grain_duration"]


def test_axis_carries_raw_generator_config():
    spec = parse_study_spec(_stack_dict())
    assert spec.axis("grain_duration").generator == {
        "ramp": {"start": 0.001, "stop": 0.002, "step": 0.0005}
    }
    assert "band" in spec.axis("density").generator


def test_y_rand_without_n_deferred_when_x_rand():
    # La X possiede n: i valori Y non si enumerano al parse (emergono in stack).
    spec = parse_study_spec(_stack_dict())
    assert spec.axis("density").values == []
    assert spec.axis("density").defers_n() is True
    assert spec.axis("grain_duration").defers_n() is False


def test_y_rand_without_n_and_no_stack_raises():
    d = _stack_dict()
    del d["stack"]
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_y_band_without_n_and_x_linear_raises():
    # Annullare l'entry stack riporta l'asse a linear: banda senza n senza
    # camminata-X e' un errore di n-ownership.
    d = _stack_dict()
    d["stack"]["density"] = None
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_x_walk_with_y_owning_n_raises():
    d = _stack_dict()
    d["axes"]["density"]["n"] = 50    # Y con n + X-walk: conflitto
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_stack_axis_unknown_raises():
    d = _stack_dict()
    d["stack"]["inesistente"] = {"base": 5}
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_stack_entry_without_base_raises():
    # Una entry sotto stack senza 'base' e' malformata (niente piu' nome-strategy).
    d = _stack_dict()
    d["stack"]["density"] = {"range": 1}
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_stack_without_duration_raises():
    d = _stack_dict()
    del d["base"]["duration"]
    with pytest.raises(ValueError):
        parse_study_spec(d)


def test_stack_seed_override_per_stream():
    d = _stack_dict()
    d["streams"] = {
        "voce_a": {"base": {"pointer": {"start": 0.1}}},
        "voce_b": {"stack": {"seed": 43}},
    }
    specs = {s.stream_id: s for s in resolve_streams(d)}
    assert specs["voce_a"].stack_seed == 42    # eredita il globale
    assert specs["voce_b"].stack_seed == 43    # override per-stream


def test_seed_autoderivation_per_stream_stable_and_decorrelated():
    d = _stack_dict()
    del d["stack"]["seed"]
    del d["axes"]["seed"]
    d["streams"] = {"voce_a": {}, "voce_b": {}}
    specs = {s.stream_id: s for s in resolve_streams(d)}
    a, b = specs["voce_a"], specs["voce_b"]
    # deterministici: due parse danno gli stessi seed
    again = {s.stream_id: s for s in resolve_streams(_dict_no_seeds())}
    assert a.resolved_y_seed() == again["voce_a"].resolved_y_seed()
    assert a.resolved_x_seed() == again["voce_a"].resolved_x_seed()
    # per-stream: stream diversi -> seed diversi (decorrelazione di default)
    assert a.resolved_y_seed() != b.resolved_y_seed()
    assert a.resolved_x_seed() != b.resolved_x_seed()
    # Y e X decorrelati anche dentro lo stesso stream
    assert a.resolved_y_seed() != a.resolved_x_seed()


def _dict_no_seeds():
    d = _stack_dict()
    del d["stack"]["seed"]
    del d["axes"]["seed"]
    d["streams"] = {"voce_a": {}, "voce_b": {}}
    return d


# --- unit della camminata-X (hz | s), stessa catena del seed -----------------------

def test_stack_unit_reserved_key_parsed():
    d = _stack_dict()
    d["stack"]["unit"] = "s"
    spec = parse_study_spec(d)
    assert spec.stack_unit == "s"
    assert "unit" not in spec.stack            # chiave riservata, non un asse
    assert spec.resolved_x_unit() == "s"


def test_stack_unit_default_is_hz():
    spec = parse_study_spec(_stack_dict())
    assert spec.stack_unit is None
    assert spec.resolved_x_unit() == "hz"


def test_stack_unit_invalid_raises():
    d = _stack_dict()
    d["stack"]["unit"] = "ms"
    with pytest.raises(ValueError, match="unit"):
        parse_study_spec(d)


def test_stack_entry_unit_allowed_and_validated():
    d = _stack_dict()
    d["stack"]["density"]["unit"] = "s"
    spec = parse_study_spec(d)
    assert spec.stack["density"]["unit"] == "s"
    d["stack"]["density"]["unit"] = "hertz"
    with pytest.raises(ValueError, match="unit"):
        parse_study_spec(d)


def test_stack_unit_bpm_accepted_at_both_levels():
    d = _stack_dict()
    d["stack"]["unit"] = "bpm"
    d["stack"]["density"]["unit"] = "bpm"
    spec = parse_study_spec(d)
    assert spec.stack_unit == "bpm"
    assert spec.stack["density"]["unit"] == "bpm"


def test_stack_unit_override_per_stream():
    d = _stack_dict()
    d["stack"]["unit"] = "s"
    d["streams"] = {
        "voce_a": {},
        "voce_b": {"stack": {"unit": "hz"}},
    }
    specs = {s.stream_id: s for s in resolve_streams(d)}
    assert specs["voce_a"].stack_unit == "s"   # eredita il globale
    assert specs["voce_b"].stack_unit == "hz"  # override per-stream


# --- distribution e drift: plumbing di parse (issue #16) --------------------------

def test_sweep_band_axis_with_gaussian_and_drift():
    # Le nuove chiavi viaggiano con la banda (sibling di base/range) e i valori
    # si risolvono al parse, dentro la banda.
    d = _spec_dict()
    d["axes"]["a"] = {
        "path": "density", "baseline": 20,
        "n": 20, "base": 5, "range": 40,
        "distribution": "gaussian", "drift": {"step": 0.1},
    }
    spec = parse_study_spec(d)
    vals = spec.axis("a").values
    assert len(vals) == 20
    assert all(5 <= v <= 45 for v in vals)
    assert parse_study_spec(d).axis("a").values == vals   # deterministico


def test_axis_generator_carries_distribution_and_drift():
    d = _stack_dict()
    d["axes"]["density"]["distribution"] = "gaussian"
    d["axes"]["density"]["drift"] = {"step": 0.1}
    spec = parse_study_spec(d)
    params = spec.axis("density").generator["band"]
    assert params["distribution"] == "gaussian"
    assert params["drift"] == {"step": 0.1}


def test_stack_entry_accepts_distribution_and_drift():
    d = _stack_dict()
    d["stack"]["density"] = {
        "base": [[0, 3], [1, 10]], "range": 1,
        "distribution": "gaussian", "drift": {"step": 0.15},
    }
    spec = parse_study_spec(d)
    assert spec.stack["density"]["drift"] == {"step": 0.15}


def test_stack_entry_still_rejects_unknown_keys():
    d = _stack_dict()
    d["stack"]["density"]["sigma"] = 2
    with pytest.raises(ValueError, match="sigma"):
        parse_study_spec(d)


def test_stream_generator_switch_strips_drift_and_distribution():
    # Uno stream che passa a values deve perdere anche le nuove chiavi di banda
    # ereditate (come gia' base/range/n/seed).
    d = _stack_dict()
    d["axes"]["density"]["distribution"] = "gaussian"
    d["axes"]["density"]["drift"] = {"step": 0.1}
    d["streams"] = {
        "voce_a": {},
        "voce_b": {"axes": {"density": {"values": [5, 10]}},
                   "stack": {"density": None}},
    }
    specs = {s.stream_id: s for s in resolve_streams(d)}
    assert specs["voce_b"].axis("density").generator == {"values": [5, 10]}


def test_global_seeds_win_over_autoderivation():
    spec = parse_study_spec(_stack_dict())
    assert spec.resolved_y_seed() == 1988
    assert spec.resolved_x_seed() == 42


def test_stream_x_override_null_returns_to_linear():
    # Uno stream riporta un asse a linear annullando l'entry stack (stack: {asse:
    # null}); l'override Y porta una banda CON n (la Y torna a possedere n). Il
    # _replace_generators rimpiazza la banda ereditata senza collisione.
    d = _stack_dict()
    d["streams"] = {
        "solo_linear": {
            "axes": {"density": {"n": 8, "base": 0, "range": 10}},
            "stack": {"density": None},
        }
    }
    spec = [s for s in resolve_streams(d) if s.stream_id == "solo_linear"][0]
    assert "density" not in (spec.stack or {})        # entry annullata -> linear
    assert spec.axis("density").defers_n() is False    # la Y possiede n
    assert len(spec.axis("density").values) == 8


# --- generatori annidati (plan nested-generators) ---------------------------------

def test_nested_base_resolved_at_parse():
    d = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {
            "a": {"path": "density", "baseline": 20, "n": 4,
                  "base": {"linear_env": [1, 10]}, "range": 0},
        },
    }
    spec = parse_study_spec(d)
    assert spec.axis("a").values == pytest.approx([1.0, 4.0, 7.0, 10.0])


def test_nested_double_resolution_parse_equals_assembly():
    # Stesso seed -> il parse (sweep) e l'assemblaggio (stack) non divergono.
    from granstudies.stack import axis_envelope

    d = {
        "study_id": "s",
        "duration": 10,
        "base": {"sample": "x.wav"},
        "axes": {
            "a": {"path": "density", "baseline": 20, "n": 4,
                  "base": {"linear_env": {"n": 3, "base": 0, "range": 9}},
                  "range": 1},
        },
        "stack": {},
    }
    spec = parse_study_spec(d)
    env = axis_envelope(
        spec.axis("a").generator, None, 10.0,
        y_seed=spec.resolved_y_seed(), x_seed=spec.resolved_x_seed(),
    )
    assert [v for _, v in env] == spec.axis("a").values


def test_stack_config_accepts_nested_node_in_base():
    d = {
        "study_id": "s",
        "duration": 10,
        "base": {"sample": "x.wav"},
        "axes": {
            "a": {"path": "density", "baseline": 20,
                  "base": 0, "range": 9},
        },
        "stack": {"a": {"base": {"values": [2, 8]}, "range": 0.5}},
    }
    spec = parse_study_spec(d)
    assert spec.stack["a"]["base"] == {"values": [2, 8]}


def test_stream_override_merges_nested_env_dict():
    # La forma-nodo e' un dict: il merge di stream fonde le chiavi (type resta).
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {
            "a": {"path": "density", "baseline": 20, "n": 4,
                  "base": {"type": "step", "linear_env": [0, 9]}, "range": 0},
        },
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {"prova": {"axes": {"a": {"base": {"linear_env": [1, 8]}}}}},
    }
    spec = [s for s in resolve_streams(data) if s.stream_id == "prova"][0]
    # type: step ereditato dal merge -> plateau: [1, 1, 1, 8]
    assert spec.axis("a").values == pytest.approx([1.0, 1.0, 1.0, 8.0])


def test_stream_override_expands_dotted_keys():
    """Una chiave puntata in un override di stream si espande in dict annidati,
    coerente con spread.over. Era la causa di fermo==mobile in
    study_versions_test: `axes.density.base.expr` finiva come chiave letterale
    ignorata dal deep-merge, e l'override non toccava l'asse (issue #29)."""
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {
            "density": {"path": "density", "baseline": 50, "n": 3,
                        "base": {"expr": "a + b", "let": {"a": 10, "b": 5}},
                        "range": 0},
        },
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {
            "solo_a": {"axes.density.base.expr": "a"},   # dotted -> density = a = 10
            "somma": {},                                  # eredita -> a + b = 15
        },
    }
    specs = {s.stream_id: s for s in resolve_streams(data)}
    # il let (a, b) si eredita via deep-merge: expr "a" con a=10 -> 10
    assert specs["solo_a"].axis("density").values == pytest.approx([10.0, 10.0, 10.0])
    assert specs["somma"].axis("density").values == pytest.approx([15.0, 15.0, 15.0])


def test_stream_override_dotted_deep_merges_with_nested():
    """Chiave puntata e forma annidata che toccano lo stesso ramo si fondono
    (il let annidato resta, la puntata cambia solo l'expr)."""
    data = {
        "study_id": "s",
        "base": {"sample": "x.wav"},
        "axes": {
            "density": {"path": "density", "baseline": 50, "n": 2,
                        "base": {"expr": "a", "let": {"a": 1}}, "range": 0},
        },
        "sweep": {"mode": "envelope", "orders": [1]},
        "streams": {
            "mix": {
                "axes": {"density": {"base": {"let": {"a": 7}}}},  # annidato: a=7
                "axes.density.base.expr": "a * 2",                  # puntato: expr
            },
        },
    }
    spec = [s for s in resolve_streams(data) if s.stream_id == "mix"][0]
    assert spec.axis("density").values == pytest.approx([14.0, 14.0])


# --- duration/onset per-stream (issue #26) ---------------------------------------

def _streams_dict():
    d = _stack_dict()
    d["streams"] = {
        "lunga": {"duration": 60, "onset": 5},
        "eredita": {},
    }
    return d


def test_stream_duration_overrides_base_duration():
    specs = {s.stream_id: s for s in resolve_streams(_streams_dict())}
    assert specs["lunga"].duration == 60      # override locale
    assert specs["eredita"].duration == 30    # eredita base.duration


def test_stream_onset_parsed_and_absent_is_none():
    specs = {s.stream_id: s for s in resolve_streams(_streams_dict())}
    assert specs["lunga"].onset == 5
    assert specs["eredita"].onset is None     # assente, non 0 esplicito


def test_top_level_onset_rejected_with_streams():
    d = _streams_dict()
    d["onset"] = 3
    with pytest.raises(ValueError, match="onset"):
        resolve_streams(d)


def test_top_level_onset_rejected_without_streams():
    d = _stack_dict()
    d["onset"] = 3
    with pytest.raises(ValueError, match="onset"):
        resolve_streams(d)


def test_stream_onset_negative_raises():
    d = _streams_dict()
    d["streams"]["lunga"]["onset"] = -1
    with pytest.raises(ValueError, match="onset"):
        resolve_streams(d)


def test_stream_onset_non_numeric_raises():
    d = _streams_dict()
    d["streams"]["lunga"]["onset"] = "dopo"
    with pytest.raises(ValueError, match="onset"):
        resolve_streams(d)


def test_entry_duration_non_positive_raises():
    # Il ramo di validazione del top-level resta vivo, ma il caso reale ora e'
    # la 'duration:' di entry promossa dal merge (il top-level di studio e'
    # vietato a monte, in resolve_streams).
    d = _stack_dict()
    d["streams"] = {"a": {"duration": 0}}
    with pytest.raises(ValueError, match="duration"):
        resolve_streams(d)


def test_entry_duration_non_numeric_raises():
    d = _stack_dict()
    d["streams"] = {"a": {"duration": "trenta"}}
    with pytest.raises(ValueError, match="duration"):
        resolve_streams(d)


def test_stack_without_base_duration_ok_if_every_stream_has_own():
    d = _stack_dict()
    del d["base"]["duration"]
    d["streams"] = {"a": {"duration": 10}, "b": {"duration": 20}}
    specs = {s.stream_id: s for s in resolve_streams(d)}
    assert specs["a"].duration == 10
    assert specs["b"].duration == 20


def test_stack_stream_without_any_duration_raises():
    d = _stack_dict()
    d["base"].pop("duration", None)
    d["streams"] = {"a": {"duration": 10}, "b": {}}
    with pytest.raises(ValueError, match="duration"):
        resolve_streams(d)


# --- divieto del duration: top-level (issue #42, D3) -----------------------------

def test_top_level_duration_rejected_without_streams():
    # Simmetrico al divieto di onset: la durata del documento non si dichiara,
    # e la durata di uno stream sta accanto allo stream ('base.duration').
    d = _stack_dict()
    d["duration"] = 30                        # ridichiarata al top: vietata
    with pytest.raises(ValueError, match="duration"):
        resolve_streams(d)


def test_top_level_duration_rejected_with_streams():
    d = _stack_dict()
    d["streams"] = {"a": {"duration": 10}}
    d["duration"] = 30
    with pytest.raises(ValueError, match="duration"):
        resolve_streams(d)


def test_top_level_duration_error_says_where_to_move_it():
    d = _stack_dict()
    d["duration"] = 30
    with pytest.raises(ValueError, match=r"base\.duration"):
        resolve_streams(d)


# --- base.duration come fonte di spec.duration (issue #42) -----------------------

def _base_duration_dict():
    """Uno stack che dichiara la durata dello stream dove va: dentro ``base:``.

    Dopo la migrazione (#42) ``_stack_dict`` la mette gia' li'; questo alias
    resta per leggibilita' dei test che parlano esplicitamente di base.duration.
    """
    return _stack_dict()


def test_base_duration_is_the_stream_default():
    # La durata di stream si scrive accanto allo stream, non al top del documento.
    spec = parse_study_spec(_base_duration_dict())
    assert spec.duration == 30


def test_base_duration_inherited_by_streams_without_their_own():
    d = _base_duration_dict()
    d["streams"] = {"lunga": {"duration": 60}, "eredita": {}}
    specs = {s.stream_id: s for s in resolve_streams(d)}
    assert specs["lunga"].duration == 60      # override di entry
    assert specs["eredita"].duration == 30    # eredita base.duration


def test_stream_duration_overrides_base_duration_in_entry():
    # Il sintomo 2: una base.duration di entry non e' piu' inerte, e la
    # duration di entry le vince sopra (catena entry > base sul merged).
    d = _base_duration_dict()
    d["streams"] = {
        "propria": {"duration": 60, "base": {"duration": 12}},
        "solo_base": {"base": {"duration": 12}},
    }
    specs = {s.stream_id: s for s in resolve_streams(d)}
    assert specs["propria"].duration == 60
    assert specs["solo_base"].duration == 12


def test_base_duration_non_positive_raises():
    d = _base_duration_dict()
    d["base"]["duration"] = 0
    with pytest.raises(ValueError, match=r"base\.duration"):
        parse_study_spec(d)


def test_base_duration_non_numeric_raises():
    d = _base_duration_dict()
    d["base"]["duration"] = "trenta"
    with pytest.raises(ValueError, match=r"base\.duration"):
        parse_study_spec(d)


def test_stack_without_any_duration_message_points_to_base():
    d = _stack_dict()
    del d["base"]["duration"]
    with pytest.raises(ValueError, match=r"base\.duration"):
        parse_study_spec(d)


def test_top_level_duration_still_wins_over_base_as_entry_override():
    # Nel documento *merged* la 'duration:' top-level non e' una chiave di
    # studio: e' la duration di entry appena promossa dal merge, e come tale
    # deve vincere su base.duration. Dentro parse_study_spec i due casi sono
    # indistinguibili (come per 'onset'), e va bene cosi': uno studio non
    # ancora migrato si comporta esattamente come prima, cosi' la fase 4 puo'
    # aggiungere base.duration e togliere il top-level in due passi separati.
    d = _base_duration_dict()
    d["duration"] = 999
    assert parse_study_spec(d).duration == 999


def _grain_dict(values):
    return {
        "study_id": "s",
        "base": {"density": 20},
        "axes": {"grain.duration": {"baseline": 0.01, "values": values}},
        "sweep": {"orders": [0]},
    }


def test_grain_duration_seconds_sotto_il_millisecondo_ammessa():
    # Il floor e' quello dinamico dell'engine (1 campione a 48k ~ 2.1e-5 s),
    # non il fallback statico di 1 ms: valori che l'engine renderizza non
    # devono essere rifiutati al parse solo perche' espressi in secondi.
    spec = parse_study_spec(_grain_dict([0.0001, 0.001]))
    assert spec.axes[0].values[0] == 0.0001


def test_grain_duration_sotto_il_floor_dinamico_rifiutata():
    with pytest.raises(ValueError, match="fuori bounds"):
        parse_study_spec(_grain_dict([1e-6]))


def test_pitch_ratio_fuori_bounds_rifiutato():
    # pitch.ratio non era mappato: qualunque valore passava. I bounds sono
    # quelli di RatioUnit nell'engine (0.001, 8.0).
    d = {
        "study_id": "s",
        "base": {"density": 20},
        "axes": {"pitch.ratio": {"baseline": 1.0, "values": [20]}},
        "sweep": {"orders": [0]},
    }
    with pytest.raises(ValueError, match="fuori bounds"):
        parse_study_spec(d)


def _loop_dict(loop_unit=None):
    base = {"density": 20, "pointer": {"loop_start": 0.1}}
    if loop_unit is not None:
        base["pointer"]["loop_unit"] = loop_unit
    return {
        "study_id": "s",
        "base": base,
        "axes": {"pointer.loop_dur": {"baseline": 0.1, "values": [0.003, 0.2]}},
        "sweep": {"orders": [0]},
    }


def test_loop_dur_normalized_sotto_il_minimo_in_secondi_ammesso():
    # 0.003 e' una frazione del sample, non 3 ms: il minimo di 0.005 s del
    # registry non si confronta senza la durata del file.
    spec = parse_study_spec(_loop_dict("normalized"))
    assert spec.axes[0].values[0] == 0.003


@pytest.mark.parametrize("loop_unit", [None, "seconds", "absolute"])
def test_loop_dur_in_secondi_sotto_il_minimo_rifiutato(loop_unit):
    with pytest.raises(ValueError, match="fuori bounds"):
        parse_study_spec(_loop_dict(loop_unit))


def test_loop_start_normalized_negativo_rifiutato():
    # Lo 0 di loop_start non dipende dalla durata del sample: sotto normalized
    # un valore negativo resta fuori bounds, e l'errore non lo chiama secondi.
    d = _loop_dict("normalized")
    d["axes"] = {"pointer.loop_start": {"baseline": 0.1, "values": [-0.1, 0.2]}}
    with pytest.raises(ValueError, match="fuori bounds") as exc:
        parse_study_spec(d)
    assert "-0.1 normalizzato" in str(exc.value)


@pytest.mark.parametrize("k", ["loop_start", "loop_end", "loop_dur"])
def test_loop_normalized_oltre_la_fine_del_file_rifiutato(k):
    # Il tetto dei loop_* e' la durata del sample: in frazioni vale 1. Oltre,
    # l'engine rifiuta lo stream.
    d = _loop_dict("normalized")
    d["axes"] = {f"pointer.{k}": {"baseline": 0.1, "values": [0.2, 1.3]}}
    with pytest.raises(ValueError, match="fuori bounds") as exc:
        parse_study_spec(d)
    assert "1.3 normalizzato" in str(exc.value)


def test_loop_normalized_errore_non_parla_di_secondi():
    # Sotto normalized i bounds sono in frazioni della durata del sample: il
    # messaggio non li etichetta "(s)" e non chiede di convertire in secondi,
    # conversione impossibile senza il file.
    d = _loop_dict("normalized")
    d["axes"] = {"pointer.loop_end": {"baseline": 0.1, "values": [1.3]}}
    with pytest.raises(ValueError) as exc:
        parse_study_spec(d)
    msg = str(exc.value)
    assert "(0, 1.0)" in msg
    assert "(s)" not in msg
    assert "secondi" not in msg
    assert "frazioni della durata del sample" in msg


def test_loop_dur_normalized_negativo_rifiutato():
    d = _loop_dict("normalized")
    d["axes"] = {"pointer.loop_dur": {"baseline": 0.1, "values": [-0.1, 0.2]}}
    with pytest.raises(ValueError, match="fuori bounds"):
        parse_study_spec(d)


@pytest.mark.parametrize(
    "axis",
    [
        {"baseline": 0.5, "values": [0]},
        {"baseline": 0, "values": [0.5]},
        {"baseline": 0.5, "ramp": {"start": 0, "stop": 0.5, "step": 0.25}},
        {"baseline": 0.5, "base": 0, "range": 0, "n": 2},
    ],
    ids=["values", "baseline", "ramp", "banda-con-n"],
)
def test_loop_dur_normalized_zero_rifiutato(axis):
    # Zero sta sotto il minimo di 0.005 s su qualunque file (issue #106).
    d = _loop_dict("normalized")
    d["axes"] = {"pointer.loop_dur": axis}
    with pytest.raises(ValueError, match="fuori bounds") as exc:
        parse_study_spec(d)
    # (0, 1.0) da solo direbbe che zero e' dentro
    assert "0 escluso" in str(exc.value)


@pytest.mark.parametrize("k", ["loop_start", "loop_end"])
def test_loop_start_e_loop_end_normalized_a_zero_ammessi(k):
    d = _loop_dict("normalized")
    d["axes"] = {f"pointer.{k}": {"baseline": 0.1, "values": [0]}}
    assert parse_study_spec(d).axes[0].values == [0]
    # e il loro errore non parla di uno zero escluso
    d["axes"] = {f"pointer.{k}": {"baseline": 0.1, "values": [1.3]}}
    with pytest.raises(ValueError) as exc:
        parse_study_spec(d)
    assert "escluso" not in str(exc.value)


# --- assi categoriali (grain.envelope) --------------------------------------

def _envelope_axis(values, interpolation="step", **axis):
    return {
        "study_id": "s",
        "base": {"onset": 0, "duration": 8, "sample": "x.wav"},
        "axes": {
            "interpolation": interpolation,
            "grain.duration": {"values": [0.001, 0.01]},
            "grain.envelope": {"values": values, **axis},
        },
        "sweep": {"mode": "discrete", "orders": [2]},
    }


def test_categorical_axis_accepts_window_names():
    # `grain.envelope` non ha min/max: il suo dominio e' il catalogo delle
    # finestre dell'engine, e i valori sono stringhe.
    spec = parse_study_spec(_envelope_axis(["hanning", "expodec", "sinc"]), "s")
    ax = spec.axis("grain.envelope")
    assert ax.values == ["hanning", "expodec", "sinc"]
    assert ax.baseline == "hanning"      # default engine, non dichiarato


def test_categorical_axis_rejects_unknown_window():
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_envelope_axis(["hanning", "banana"]), "s")
    e = exc.value
    assert e.key == ("axes", "grain.envelope", "values")
    assert "banana" in e.msg


def test_categorical_axis_requires_step_interpolation():
    # Il ``linear`` qui e' quello di studio (``axes.interpolation``): l'errore
    # nomina la chiave che lo dichiara, non quella assente sull'asse.
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_envelope_axis(["hanning", "expodec"], "linear"), "s")
    assert exc.value.key == ("axes", "interpolation")


_ENVELOPE_INTERP_YAML = {
    "sull'asse": (
        "axes:\n"
        "  grain.envelope:\n"
        "    values: [expodec, sinc]\n"
        "    interpolation: cubic\n",
        ("axes", "grain.envelope", "interpolation"),
        4,
        "dichiarata sull'asse: cubic",
    ),
    "ereditata": (
        "axes:\n"
        "  interpolation: linear\n"
        "  grain.envelope:\n"
        "    values: [expodec, sinc]\n",
        ("axes", "interpolation"),
        2,
        "ereditata da 'axes.interpolation': linear",
    ),
    "default": (
        "axes:\n"
        "  grain.envelope:\n"
        "    values: [expodec, sinc]\n",
        ("axes", "grain.envelope"),
        2,
        "nessuna dichiarata, vale il default linear",
    ),
}


@pytest.mark.parametrize("fonte", list(_ENVELOPE_INTERP_YAML))
def test_categorical_axis_interpolation_errore_nomina_la_chiave_che_la_dichiara(fonte):
    # L'interpolazione di un asse viene da tre posti: l'asse, 'axes.
    # interpolation', o il default linear che nessuno scrive. L'errore deve
    # puntare alla chiave che c'e' davvero (con la sua riga) e dire da dove
    # viene il valore: "dichiarato: linear" su un file che non lo scrive da
    # nessuna parte manda a cercare una chiave che non esiste.
    from granstudies import yaml_loc

    axes, key, line, fonte_msg = _ENVELOPE_INTERP_YAML[fonte]
    text = (
        "study_id: s\n"
        + axes
        + "base: {duration: 8, sample: x.wav}\n"
        + "sweep: {mode: discrete}\n"
    )
    data, locs = yaml_loc.loads(text, source="study.yml")
    with pytest.raises(SpecError) as exc:
        parse_study_spec(data, "s", locs=locs)
    e = exc.value
    assert e.key == key
    assert e.line == line + 1          # +1: la riga di study_id
    assert fonte_msg in e.msg
    assert "grain.envelope" in e.hint


def test_categorical_axis_accetta_l_alias_dell_engine():
    # `triangle` e' un alias di `bartlett` nel catalogo: l'engine lo accetta,
    # quindi anche il parse.
    spec = parse_study_spec(_envelope_axis(["triangle", "bartlett"]), "s")
    assert spec.axis("grain.envelope").values == ["triangle", "bartlett"]


def test_categorical_axis_baseline_fuori_catalogo_rifiutato():
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_envelope_axis(["hanning"], baseline="banana"), "s")
    assert exc.value.key == ("axes", "grain.envelope", "baseline")
    assert "banana" in exc.value.msg
    assert "expodec" in exc.value.hint     # il rimedio elenca il catalogo


def test_categorical_axis_con_path_esplicito():
    # Il dominio e' del path, non del nome dell'asse.
    d = _envelope_axis(["hanning"])
    d["axes"]["finestra"] = d["axes"].pop("grain.envelope")
    d["axes"]["finestra"]["path"] = "grain.envelope"
    d["axes"]["finestra"]["values"] = ["expodec", "sinc"]
    assert parse_study_spec(d, "s").axis("finestra").values == ["expodec", "sinc"]
    d["axes"]["finestra"]["values"] = ["banana"]
    with pytest.raises(SpecError) as exc:
        parse_study_spec(d, "s")
    assert exc.value.key == ("axes", "finestra", "values")


def test_categorical_axis_valore_non_nome_e_spec_error():
    # Un nodo-expr (un dict) non e' un nome: errore di parse col path, non un
    # TypeError grezzo dal confronto con il catalogo.
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_envelope_axis(["hanning", {"expr": "1"}]), "s")
    assert exc.value.key == ("axes", "grain.envelope", "values")


def test_categorical_axis_vuole_values():
    # ramp e banda generano numeri: fra due nomi non c'e' rampa ne' banda.
    d = _envelope_axis(["hanning"])
    d["axes"]["grain.envelope"] = {"ramp": {"start": 1, "stop": 3, "step": 1}}
    with pytest.raises(SpecError) as exc:
        parse_study_spec(d, "s")
    assert exc.value.key == ("axes", "grain.envelope")
    assert "values" in exc.value.hint


@pytest.mark.parametrize(
    "gen",
    [
        {"ramp": {"start": "hanning", "stop": "sinc", "step": 1}},
        {"base": "hanning", "range": 1, "n": 2},
        {"base": "hanning", "range": 1},
    ],
    ids=["ramp", "banda", "banda-senza-n"],
)
def test_categorical_axis_generatore_con_nomi_e_spec_error(gen):
    # Su un asse categoriale chi sbaglia generatore ci scrive dei nomi, non dei
    # numeri: l'errore dev'essere lo SpecError col rimedio, non il TypeError
    # dell'aritmetica di ramp/banda su una stringa (che il parse esegue prima
    # di arrivare al controllo del dominio), ne' il rimando alla camminata-X.
    d = _envelope_axis(["hanning"])
    d["axes"]["grain.envelope"] = gen
    with pytest.raises(SpecError) as exc:
        parse_study_spec(d, "s")
    assert exc.value.key == ("axes", "grain.envelope")
    assert "values" in exc.value.hint


def test_categorical_axis_values_scalare_chiede_la_lista():
    # ``values: expodec`` senza parentesi e' lo sbaglio naturale su un asse di
    # nomi (in stack ne serve uno per stream): l'errore deve chiedere la lista,
    # non accusare la lettera 'e' in cui la stringa verrebbe spezzata.
    with pytest.raises(SpecError) as exc:
        parse_study_spec(_envelope_axis("expodec"), "s")
    e = exc.value
    assert e.key == ("axes", "grain.envelope", "values")
    assert "'e'" not in e.msg
    assert "lista" in e.msg
    assert "[expodec]" in e.hint


def test_categorical_axis_camminata_x_non_suggerisce_la_banda():
    # La camminata-X possiede n e vorrebbe una banda sulla Y: su un asse
    # categoriale la banda e' vietata, quindi il rimedio non puo' proporla.
    d = _envelope_axis(["expodec"])
    d["stack"] = {"grain.envelope": {"base": 2, "range": 1}}
    with pytest.raises(SpecError) as exc:
        parse_study_spec(d, "s")
    e = exc.value
    assert e.key == ("stack", "grain.envelope")
    assert "banda" not in e.hint
    assert "stack.grain.envelope" in e.hint
