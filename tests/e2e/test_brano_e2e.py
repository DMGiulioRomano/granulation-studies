"""`make brano` rende davvero (#78): dal documento in radice agli stem.

Il target chiama la CLI dell'engine senza passare da granstudies, quindi la
cucitura da provare e' quella del Makefile: i path relativi alla radice del
repo, che per l'engine non e' casa sua.
"""
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf
import yaml

from granstudies import engine_bridge

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not os.path.isdir(engine_bridge.ENGINE_SRC),
                       reason="submodule engine non inizializzato"),
    pytest.mark.skipif(shutil.which("make") is None, reason="make non disponibile"),
]


def _stream(sid, onset, density=20):
    return {"stream_id": sid, "onset": onset, "duration": 0.5, "sample": "s.wav",
            "density": density, "grain": {"duration": 0.05}}


@pytest.fixture
def repo(tmp_path):
    shutil.copy(os.path.join(ROOT, "Makefile"), tmp_path)
    shutil.copytree(os.path.join(ROOT, "make"), tmp_path / "make")
    (tmp_path / "engine").symlink_to(os.path.join(ROOT, "engine"))
    (tmp_path / "pyproject.toml").write_text("")
    os.utime(tmp_path / "pyproject.toml", (1, 1))
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / ".installed").write_text("")
    (tmp_path / "samples").mkdir()
    t = np.arange(48000) / 48000
    sf.write(str(tmp_path / "samples" / "s.wav"), 0.5 * np.sin(2 * np.pi * 220 * t), 48000)
    _scrivi(tmp_path, [_stream("a", 0), _stream("b", 0.5)])
    return tmp_path


def _scrivi(repo, streams, path="brano.yml"):
    (repo / path).write_text(yaml.safe_dump({"seed": 5, "duration": 1, "streams": streams}))


def _brano(repo, *argv):
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
    env["MPLBACKEND"] = "Agg"
    out = subprocess.run(["make", "-C", str(repo), "brano", f"PY={sys.executable}",
                          "JOBS=1", *argv], capture_output=True, text=True, env=env)
    assert out.returncode == 0, (out.stdout + out.stderr)[-3000:]
    return out.stdout


def _suona(path):
    data, _ = sf.read(str(path))
    assert data.size and float(np.max(np.abs(data))) > 0, path
    return data


def _radice(repo):
    return sorted(p.name for p in repo.iterdir())


def test_uno_stem_per_stream_e_tutto_sotto_generated_brano(repo):
    prima = _radice(repo)
    _brano(repo)
    d = repo / "generated" / "brano"
    for sid in ("a", "b"):
        _suona(d / f"brano__{sid}.aif")
    assert (d / "logs").is_dir() and (d / "cache").is_dir()
    assert _radice(repo) == sorted(prima + ["generated"])
    assert [p.name for p in (repo / "generated").iterdir()] == ["brano"]


def test_si_rende_solo_lo_stream_ritoccato_e_force_li_rifa_tutti(repo):
    _brano(repo)
    _scrivi(repo, [_stream("a", 0, density=40), _stream("b", 0.5)])
    out = _brano(repo)
    assert "[CACHE] a: DIRTY" in out and "[CACHE] b: clean" in out
    assert "clean" not in _brano(repo, "FORCE=1")


def test_cambiare_formato_non_lascia_stem_vecchi(repo):
    _brano(repo)
    vecchio = _suona(repo / "generated" / "brano" / "brano__a.aif")
    _scrivi(repo, [_stream("a", 0, density=40), _stream("b", 0.5)])
    _brano(repo, "FORMAT=wav")
    _brano(repo)
    nuovo = _suona(repo / "generated" / "brano" / "brano__a.aif")
    assert not np.array_equal(vecchio, nuovo)


def test_due_documenti_con_gli_stessi_id_non_si_scambiano_gli_stem(repo):
    _scrivi(repo, [_stream("a", 0, density=60)], "altro.yml")
    _brano(repo)
    primo = _suona(repo / "generated" / "brano" / "brano__a.aif")
    _brano(repo, "BRANO_YML=altro.yml")
    _brano(repo)
    assert np.array_equal(primo, _suona(repo / "generated" / "brano" / "brano__a.aif"))


def test_sv_rende_il_mix_con_la_sessione(repo):
    _brano(repo, "SV=1")
    d = repo / "generated" / "brano"
    _suona(d / "brano.aif")
    assert (d / "brano.sv").is_file()


@pytest.mark.skipif(shutil.which("csound") is None, reason="csound non installato")
def test_il_renderer_csound_trova_la_sua_orchestra(repo):
    """I default dell'engine (`csound/main.orc`, `src`) sono relativi al cwd, che
    qui e' la radice del lavoro e non quella del motore."""
    prima = _radice(repo)
    _brano(repo, "RENDERER=csound")
    _suona(repo / "generated" / "brano" / "brano__a.aif")
    assert _radice(repo) == sorted(prima + ["generated"])
