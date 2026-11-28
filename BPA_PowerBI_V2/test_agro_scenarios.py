from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import agro_scenarios as ag
import config


@pytest.fixture(scope="module")
def setup():
    bundle, version = ag.model()
    clean, is_log = ag.historical()
    cols = bundle["feature_columns"]
    return bundle, clean, cols, clean[cols].agg(["min", "max"]), is_log


def test_reference_and_forwarded_inputs(setup):
    bundle, clean, cols, bounds, log = setup
    published = pd.read_csv(config.PREDICTIONS_PATH)
    i = published.index[published.Conjunto_Seleccion.eq("Entrenamiento")][0]
    values = clean.loc[i, cols].astype(float).to_dict()
    with patch.object(bundle["model"], "predict", wraps=bundle["model"].predict) as spy:
        pred, _ = ag.estimate(bundle, dict(reversed(list(values.items()))), bounds, log)
        assert pred == pytest.approx(published.loc[i,"Produccion_Predicha_t"], abs=1e-6, rel=0)
        values[ag.AREA] = bounds.loc["max", ag.AREA]*2
        _, flags = ag.estimate(bundle, values, bounds, log)
        assert flags and list(spy.call_args.args[0]) == cols
        assert spy.call_args.args[0].iloc[0][ag.AREA] == values[ag.AREA]
        assert not spy.call_args.args[0].equals(spy.call_args_list[0].args[0])


@pytest.mark.parametrize("value", [None, np.inf, -1, "abc", 0])
def test_invalid(setup, value):
    bundle, clean, cols, bounds, log = setup
    values = clean.loc[0, cols].to_dict()
    values[ag.AREA] = value
    with pytest.raises(ValueError):
        ag.estimate(bundle, values, bounds, log)


def test_contract(setup):
    bundle, clean, cols, bounds, log = setup
    for drop in [True, False]:
        values = clean.loc[0, cols].to_dict()
        if drop:
            values.pop(ag.AREA)
        else:
            values["Temperatura"] = 22
        with pytest.raises(ValueError):
            ag.estimate(bundle, values, bounds, log)


def test_storage(tmp_path):
    base = ag.scenario({}, {}, 0, [], "test", "Base", "prueba")
    alt = ag.scenario({}, {}, 15, [], "test", "Alternativa", "prueba", base)
    for _ in range(2):
        ag.save([base,alt], tmp_path)
    saved = ag.history(tmp_path)
    assert len(saved) == 2 and saved.delta_t.tolist() == [0, 15]
    assert saved.delta_pct.isna().all() and saved.loc[1,"baseline_scenario_id"] == base["scenario_id"]


def test_navigation_and_manual_input():
    at = AppTest.from_file("app.py", default_timeout=30).run()
    assert not at.exception and not at.metric
    next(w for w in at.radio if w.label == "Navegación").set_value("Simulador").run()
    next(w for w in at.radio if w.label == "Origen de las entradas").set_value("Ingreso manual").run()
    next(w for w in at.button if w.label == "Estimar producción").click().run()
    assert at.error and not at.metric
    next(w for w in at.radio if w.label=="Navegación").set_value("Comparar escenarios").run()
    assert at.info and not at.exception


def test_round_trip_in_ui(tmp_path, monkeypatch):
    original_save, original_history = ag.save, ag.history
    monkeypatch.setattr(ag, "save", lambda rows: original_save(rows, tmp_path))
    monkeypatch.setattr(ag, "history", lambda directory=tmp_path: original_history(directory))
    at = AppTest.from_file("app.py", default_timeout=30).run()
    next(w for w in at.radio if w.label == "Navegación").set_value("Simulador").run()
    def press(label):
        next(w for w in at.button if w.label == label).click().run()
        assert not at.exception
    press("Estimar producción")
    press("Comparar esta base")
    press("Calcular comparación")
    press("Guardar comparación")
    press("Guardar comparación")
    frame = original_history(tmp_path)
    assert len(frame) == frame.scenario_id.nunique() == 4
    np.testing.assert_allclose(frame.delta_t, frame.predicted_production_t - frame.baseline_predicted_t)
    next(w for w in at.radio if w.label == "Navegación").set_value("Historial").run()
    press("Abrir copia en el simulador")
    press("Estimar producción")
    assert at.metric and not at.exception
