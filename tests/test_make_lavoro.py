"""`make brano` e `make samples`: i due target del lavoro, non dello studio (#78).

Girano sempre in un repo finto (il Makefile e `make/` copiati in `tmp_path`):
`make samples` scrive in `samples/`, e nel repo vero li' ci sono i file di chi
ci lavora. Del brano qui si guarda il comando che make lancerebbe (`make -n`);
il render vero sta in `tests/e2e/test_brano_e2e.py`.
"""
import os
import re
import shlex
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

pytestmark = pytest.mark.skipif(shutil.which("make") is None, reason="make non disponibile")


@pytest.fixture
def repo(tmp_path):
    """`tmp_path/lavoro`, col corpus nel repo accanto come nel default di REFS."""
    r = tmp_path / "lavoro"
    r.mkdir()
    shutil.copy(os.path.join(ROOT, "Makefile"), r)
    shutil.copytree(os.path.join(ROOT, "make"), r / "make")
    # Il venv risulta gia' installato: nessun test deve far partire pip.
    (r / "pyproject.toml").write_text("")
    os.utime(r / "pyproject.toml", (1, 1))
    (r / ".venv").mkdir()
    (r / ".venv" / ".installed").write_text("")
    (r / "samples").mkdir()
    (r / "samples" / "README.md").write_text("manifest")
    return r


def _make(repo, *argv):
    # Le variabili di chi lancia la suite (`make tests JOBS=4`) non sono del test.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
    return subprocess.run(["make", "-C", str(repo), *argv],
                          capture_output=True, text=True, env=env)


# --- make brano ---------------------------------------------------------------

def _comando(repo, *argv):
    """argv dell'engine come lo lancerebbe `make brano`."""
    out = _make(repo, "-n", "brano", *argv)
    assert out.returncode == 0, out.stderr
    riga = next(r for r in out.stdout.replace("\\\n", " ").splitlines()
                if "engine/src/main.py" in r)
    return shlex.split(riga.split("engine/src/main.py", 1)[1])


def _valore(argv, flag):
    return argv[argv.index(flag) + 1]


def test_senza_il_documento_lo_dice(repo):
    out = _make(repo, "brano")
    assert out.returncode != 0
    detto = out.stdout + out.stderr
    assert "brano.yml" in detto and "BRANO_YML" in detto
    assert not (repo / "generated").exists()


def test_un_percorso_che_non_c_e_e_nominato(repo):
    (repo / "brano.yml").write_text("streams: []\n")
    out = _make(repo, "brano", "BRANO_YML=configs/altro.yml")
    assert out.returncode != 0
    assert "configs/altro.yml" in out.stdout + out.stderr


def test_il_default_e_brano_yml_in_radice_e_tutto_sta_sotto_generated_brano(repo):
    (repo / "brano.yml").write_text("streams: []\n")
    argv = _comando(repo)
    assert argv[:2] == ["brano.yml", "generated/brano/brano.aif"]
    assert _valore(argv, "--renderer") == "numpy"
    assert _valore(argv, "--samples-dir") == "samples"
    assert _valore(argv, "--log-dir") == "generated/brano/logs"
    assert _valore(argv, "--cache-dir").startswith("generated/brano/cache")
    assert "--per-stream" in argv and "--cache" in argv
    assert "--export-sv" not in argv and "--visualize" not in argv
    core = subprocess.run(["getconf", "_NPROCESSORS_ONLN"], capture_output=True, text=True)
    assert _valore(argv, "--jobs") == (core.stdout.strip() or "auto")


@pytest.mark.parametrize("variabile, yml, out", [
    ("BRANO=risacca", "risacca.yml", "generated/brano/risacca.aif"),
    ("BRANO_YML=configs/risacca.yml", "configs/risacca.yml", "generated/brano/risacca.aif"),
])
def test_il_documento_si_cambia_e_l_audio_ne_prende_il_nome(repo, variabile, yml, out):
    """Il nome dell'audio viene dal documento, non da BRANO: la cache dell'engine
    e' per nome di documento, e due documenti che scrivessero gli stessi stem
    si crederebbero a vicenda gia' resi."""
    (repo / yml).parent.mkdir(exist_ok=True)
    (repo / yml).write_text("streams: []\n")
    assert _comando(repo, variabile)[:2] == [yml, out]


def test_i_flag_arrivano_all_engine(repo):
    (repo / "brano.yml").write_text("streams: []\n")
    argv = _comando(repo, "FORMAT=wav", "VISUALIZE=1", "JOBS=3", "RENDERER=csound")
    assert argv[1] == "generated/brano/brano.wav"
    assert _valore(argv, "--format") == "wav"
    assert _valore(argv, "--jobs") == "3"
    assert _valore(argv, "--renderer") == "csound"
    assert "--visualize" in argv


def test_sv_passa_al_mix(repo):
    """L'engine ignora --export-sv sotto --per-stream."""
    (repo / "brano.yml").write_text("streams: []\n")
    argv = _comando(repo, "SV=1")
    assert "--export-sv" in argv
    assert "--per-stream" not in argv and "--cache" not in argv


def test_ogni_formato_ha_la_sua_cache(repo):
    """Il manifest dell'engine non sa il formato: con una cache sola, dopo un
    render in wav gli stem .aif di prima risultano `clean` e restano vecchi."""
    (repo / "brano.yml").write_text("streams: []\n")
    cache = [_valore(_comando(repo, *f), "--cache-dir")
             for f in ([], ["FORMAT=wav"], ["FORMAT=flac"])]
    assert len(set(cache)) == 3


def test_force_butta_la_cache_prima_del_render(repo):
    (repo / "brano.yml").write_text("streams: []\n")
    assert "rm -rf" not in _make(repo, "-n", "brano").stdout
    assert "rm -rf \"generated/brano/cache\"\n" in _make(repo, "-n", "brano", "FORCE=1").stdout


def test_una_cartella_con_uno_spazio_resta_una_sola(repo):
    """Senza virgolette FORCE=1 cancellerebbe `mio`, non `mio brano/cache`."""
    (repo / "brano.yml").write_text("streams: []\n")
    (repo / "mio").mkdir()
    (repo / "mio" / "appunti.txt").write_text("mio")
    (repo / "mio brano" / "cache").mkdir(parents=True)
    out = _make(repo, "brano", "BRANO_DIR=mio brano", "FORCE=1", "PY=true")
    assert out.returncode == 0, out.stderr
    assert (repo / "mio" / "appunti.txt").read_text() == "mio"
    assert not (repo / "mio brano" / "cache").exists()
    argv = _comando(repo, "BRANO_DIR=mio brano")
    assert argv[1] == "mio brano/brano.aif"
    assert _valore(argv, "--log-dir") == "mio brano/logs"
    assert _valore(argv, "--cache-dir") == "mio brano/cache/aif"


# --- make samples -------------------------------------------------------------

@pytest.fixture
def refs(repo):
    d = repo.parent / "PythonGranularEngine" / "refs"
    d.mkdir(parents=True)
    for n in ("001.wav", "voce lunga.wav", "b.flac", "c.aif", "d.aiff", "note.txt"):
        (d / n).write_text("corpus " + n)
    return d


AUDIO = ["001.wav", "b.flac", "c.aif", "d.aiff", "voce lunga.wav"]


def _link(repo):
    return sorted(p.name for p in (repo / "samples").iterdir() if p.is_symlink())


def test_samples_popola_un_clone_pulito(repo, refs):
    out = _make(repo, "samples")
    assert out.returncode == 0, out.stderr
    assert _link(repo) == AUDIO
    for n in AUDIO:
        assert (repo / "samples" / n).read_text() == "corpus " + n
    assert "5 symlink" in out.stdout


def test_samples_senza_corpus_lo_dice(repo):
    out = _make(repo, "samples")
    assert out.returncode != 0
    assert "../PythonGranularEngine/refs" in out.stdout and "REFS=" in out.stdout


@pytest.mark.parametrize("assoluto", [True, False])
def test_samples_da_un_altro_corpus(repo, assoluto):
    altro = repo.parent / "altro corpus"
    altro.mkdir()
    (altro / "x.wav").write_text("altro")
    out = _make(repo, "samples", f"REFS={altro if assoluto else '../altro corpus'}")
    assert out.returncode == 0, out.stderr
    assert (repo / "samples" / "x.wav").read_text() == "altro"


def test_samples_non_tocca_i_file_veri(repo, refs):
    """Un file copiato a mano in samples/ non e' versionato: sostituirlo con un
    symlink omonimo lo perderebbe."""
    s = repo / "samples"
    (s / "001.wav").write_text("mio")
    (s / "silenzi.wav").write_text("mio")
    (s / "corpus.wav").symlink_to(refs / "001.wav")
    out = _make(repo, "samples")
    assert out.returncode == 0, out.stderr
    assert not (s / "001.wav").is_symlink() and (s / "001.wav").read_text() == "mio"
    assert (s / "silenzi.wav").read_text() == "mio"
    assert (s / "README.md").read_text() == "manifest"
    assert os.readlink(s / "corpus.wav") == str(refs / "001.wav")
    assert "4 symlink" in out.stdout
    assert "samples/001.wav" in out.stdout      # il file lasciato si nomina


def test_samples_rifa_i_link_e_toglie_i_rotti(repo, refs):
    s = repo / "samples"
    (s / "001.wav").symlink_to("/non/esiste/001.wav")
    (s / "sparito.wav").symlink_to("/non/esiste/sparito.wav")
    out = _make(repo, "samples")
    assert out.returncode == 0, out.stderr
    assert (s / "001.wav").read_text() == "corpus 001.wav"
    assert _link(repo) == AUDIO
    assert "samples/sparito.wav" in out.stdout
    assert _make(repo, "samples").returncode == 0 and _link(repo) == AUDIO


def test_samples_non_guarda_nelle_sottocartelle(repo, refs):
    """I link li' dentro non li ha fatti il target, e non li toglie."""
    d = repo / "samples" / "Untitled"
    d.mkdir()
    (d / "x.wav").symlink_to("/non/esiste/x.wav")
    assert _make(repo, "samples").returncode == 0
    assert (d / "x.wav").is_symlink()


# --- help e .gitignore --------------------------------------------------------

def test_l_help_nomina_i_due_target(repo):
    out = _make(repo, "help").stdout
    assert re.search(r"^\s*make brano\b", out, re.M)
    assert re.search(r"^\s*make samples\b", out, re.M)
    for v in ("BRANO=", "BRANO_YML=", "FORMAT=", "VISUALIZE=", "SV=", "RENDERER=", "FORCE=", "REFS="):
        assert v in out, v


def test_gli_artefatti_di_pge_ui_sono_ignorati(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    shutil.copy(os.path.join(ROOT, ".gitignore"), tmp_path)

    def ignorato(path):
        return subprocess.run(["git", "-C", str(tmp_path), "check-ignore", "-q", path]).returncode == 0

    assert ignorato("output/brano.aif") and ignorato("cache/peaks.json")
    assert ignorato(".vscode/settings.json")
    # solo in radice: altrove `cache/` e `output/` sono nomi come gli altri
    assert not ignorato("src/cache/x.py") and not ignorato("brano.yml")
