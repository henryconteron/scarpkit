"""Desktop checks called after opening an editable QGIS measurement."""

import json
from copy import deepcopy
from unittest.mock import patch


def verify_session_guards(panel, work):
    from qgis.PyQt.QtWidgets import QMessageBox
    from scarpkit_qgis.language import translate
    from scarpkit_qgis.review import _comparison_entries

    source = work / "session-guard-original.json"
    candidate = work / "session-guard-candidate.json"
    panel.save_session_to(source)
    original = json.loads(source.read_text(encoding="utf-8"))
    active = original["active"]
    assert panel.metrics is not None
    before = panel.measurement_record()
    for name in (" Actual ", "CURRENT"):
        with patch("scarpkit_qgis.panel.QInputDialog.getText", return_value=(name, True)):
            panel.keep_alternative()
        assert panel.measurement_record() == before

    def modified(group, key, value):
        copy = deepcopy(original)
        copy["profiles"][active][group][key] = value
        candidate.write_text(json.dumps(copy), encoding="utf-8")

    profiles = panel.profiles
    for group, key, value in (
        ("sampling", "length_m", panel.metadata["length_m"] * 3),
        ("sampling", "elevation_band", 2**31),
        ("parameters", "window_shift", -1.0),
        ("parameters", "center_sigma", 1000000.0),
    ):
        modified(group, key, value)
        try:
            panel.open_session_from(candidate)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Invalid saved setting was accepted: {key}")
        assert panel.profiles is profiles and panel.measurement_record() == before

    modified("parameters", "window_shift", 0.012345678)
    with patch("scarpkit_qgis.panel.QMessageBox.question", return_value=QMessageBox.StandardButton.Cancel):
        panel.open_session_from(candidate, confirm=True)
    assert panel.profiles is profiles and panel.measurement_record() == before
    panel.open_session_from(candidate)
    assert panel.measurement_record()["parameters"]["window_shift"] == 0.012345678
    panel.save_session_to(candidate)
    restored = json.loads(candidate.read_text(encoding="utf-8"))
    assert restored["profiles"][active]["parameters"]["window_shift"] == 0.012345678

    panel.open_session_from(source)
    assert panel.measurement_record() == before
    with patch("scarpkit_qgis.panel.QInputDialog.getText", return_value=("Legacy example", True)):
        panel.keep_alternative()
    panel.save_session_to(candidate)
    legacy = json.loads(candidate.read_text(encoding="utf-8"))
    legacy["profiles"][active]["alternatives"][-1]["name"] = "Actual"
    candidate.write_text(json.dumps(legacy), encoding="utf-8")
    panel.open_session_from(candidate)
    entries = _comparison_entries(panel.metrics, panel.review.alternatives, lambda s: translate("es", s))
    assert entries[0][0] == "Actual" and entries[-1][0] == "Alternativa · Actual"
    assert panel.measurement_record()["interpretations"]["alternatives"][-1]["name"] == "Actual"
    # The archived values are references only and must never replace the fit.
    exported = panel.export_to(work) / "measurement.json"
    archived = json.loads(exported.read_text(encoding="utf-8"))
    panel.open_session_from(exported)
    assert not panel.status_message[0].startswith("Recalculated results")
    archived["software"]["scarpkit"] = "0.2.1rc10"
    older = exported.with_name("older.json")
    older.write_text(json.dumps(archived), encoding="utf-8")
    with patch("scarpkit_qgis.panel.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
        panel.open_session_from(older, confirm=True)
    assert panel.status_message[0].startswith("Opened data from scarpkit")
    archived["metrics"]["vertical_separation"] += 1.0
    archived["interpretations"]["alternatives"][-1]["metrics"]["scarp_center"] += 3.0
    edited = exported.with_name("edited.json")
    edited.write_text(json.dumps(archived), encoding="utf-8")
    original_bytes = edited.read_bytes()
    panel.open_session_from(edited)
    message, error, detail = panel.status_message
    assert error and message.startswith("Recalculated results")
    assert "Vs [1]" in detail["fields"] and "C [" in detail["fields"]
    assert edited.read_bytes() == original_bytes
    assert panel.measurement_record()["metrics"] == before["metrics"]
    panel.open_session_from(source)
    assert panel.measurement_record() == before
