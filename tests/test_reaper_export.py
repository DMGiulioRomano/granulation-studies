"""Il .rpp porta gli audio al proprio onset, una traccia per voce logica."""
import os

import yaml

from granstudies.reaper_export import document_to_rpp


def _fixture(tmp_path):
    """Due versioni della voce 'fratelli_1' + una voce singola con onset."""
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    for name in ("v__fratelli_1__d=0", "v__fratelli_1__d=3", "v__cugini_1"):
        (audio_dir / f"{name}.aif").write_bytes(b"FORM")
    doc = {
        "duration": 300,
        "streams": [
            {"stream_id": "fratelli_1__d=0", "onset": 0, "duration": 50},
            {"stream_id": "fratelli_1__d=3", "onset": 150, "duration": 50},
            {"stream_id": "cugini_1", "onset": 100, "duration": 50},
        ],
    }
    ypath = tmp_path / "v.yml"
    ypath.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return str(ypath), str(audio_dir)


def test_una_traccia_per_voce_logica(tmp_path):
    ypath, audio_dir = _fixture(tmp_path)
    out = str(tmp_path / "reaper" / "v.rpp")
    assert document_to_rpp(ypath, audio_dir, out, process="v") == out
    text = open(out, encoding="utf-8").read()
    # Due voci logiche (fratelli_1, cugini_1), tre item: le due versioni di
    # fratelli_1 stanno sulla stessa traccia.
    assert text.count("<TRACK") == 2
    assert text.count("<ITEM") == 3
    assert 'NAME "fratelli_1"' in text
    # L'onset diventa POSITION: niente padding, a differenza del .sv.
    assert "POSITION 150.0" in text
    assert "POSITION 100.0" in text
    # Path relativo alla cartella del progetto.
    assert 'FILE "../audio/v__cugini_1.aif"' in text
    # Nessun envelope: il .rpp e' solo audio.
    assert "POINT" not in text and "PARMENV" not in text


def test_stem_mancante_non_scrive_nulla(tmp_path):
    ypath, audio_dir = _fixture(tmp_path)
    os.remove(os.path.join(audio_dir, "v__cugini_1.aif"))
    out = str(tmp_path / "reaper" / "v.rpp")
    assert document_to_rpp(ypath, audio_dir, out, process="v") is None
    assert not os.path.exists(out)


def test_documento_vuoto_non_scrive_nulla(tmp_path):
    ypath = tmp_path / "v.yml"
    ypath.write_text("", encoding="utf-8")
    out = str(tmp_path / "reaper" / "v.rpp")
    assert document_to_rpp(str(ypath), str(tmp_path), out, process="v") is None
    assert not os.path.exists(out)
