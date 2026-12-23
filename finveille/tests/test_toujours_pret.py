"""Étape 64 : une réponse connue s'affiche tout de suite, sa mise à jour se fait en arrière-plan (ui._resilient)."""

import threading
import time

import pytest

import ui
from core import capacity


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setitem(ui.LIVE, "on", True)
    for name in ("LAST_GOOD", "UNKNOWN", "_STAMPS"):
        monkeypatch.setattr(ui, name, capacity.Memory())
    monkeypatch.setattr(ui, "_BEHIND", {})


def aged(key, seconds):
    ui._STAMPS.put(key, (time.monotonic() - seconds, ui.LAST_GOOD.get(key)))


def wait_until(check, seconds=5):
    end = time.monotonic() + seconds
    while not check() and time.monotonic() < end:
        time.sleep(0.01)
    assert check()


def test_une_reponse_perimee_s_affiche_sans_attendre(live):
    answers, gate = iter([["ancien"], ["neuf"]]), threading.Event()
    gate.set()

    def fetch():
        gate.wait(5)
        return next(answers)

    assert ui._resilient("quotes", fetch) == ["ancien"]
    aged("quotes|()", 90)
    gate.clear()  # la source devient lente
    start = time.monotonic()
    assert ui._resilient("quotes", fetch) == ["ancien"] and time.monotonic() - start < 1
    gate.set()
    wait_until(lambda: ui.LAST_GOOD.get("quotes|()") == ["neuf"])
    assert ui._resilient("quotes", fetch) == ["neuf"]


def test_une_reponse_trop_ancienne_est_redemandee(live):
    ui._remember("quotes|()", ["hier"])
    aged("quotes|()", 3 * 3600)
    assert ui._resilient("quotes", lambda: ["neuf"]) == ["neuf"]


def test_une_panne_en_arriere_plan_garde_la_reponse(live):
    ui._remember("quotes|()", ["connu"])
    aged("quotes|()", 90)
    assert ui._resilient("quotes", lambda: 1 / 0) == ["connu"]
    wait_until(lambda: ui._BEHIND["quotes|()"] <= time.monotonic())
    assert ui._resilient("quotes", lambda: 1 / 0) == ["connu"]


def test_un_seul_telechargement_a_la_fois(live):
    calls = []

    def fetch():
        calls.append(1)
        time.sleep(0.1)
        return [1]

    threads = [threading.Thread(target=ui._resilient, args=("place", fetch)) for _ in range(5)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert calls == [1] and not ui._FLIGHTS


def test_la_page_recoit_une_copie(live):
    ui._remember("quotes|()", ["b", "a"])
    ui._resilient("quotes", list).sort()
    assert ui.LAST_GOOD.get("quotes|()") == ["b", "a"]


def test_des_statistiques_incompletes_gardent_les_precedentes_et_reessaient_vite(live, monkeypatch):
    monkeypatch.setattr(ui.macro, "fetch_all", lambda start: ({"a": 1, "b": 2}, []))
    assert ui.load_macro("2016")[0] == {"a": 1, "b": 2} and ui._age("macro|('2016',)") < 5
    monkeypatch.setattr(ui.macro, "fetch_all", lambda start: ({"a": 3}, ["b : ReadTimeout"]))
    value = ui._remember("macro|('2016',)", ui._raw(ui._macro)("2016"))
    assert value[0] == {"a": 3, "b": 2}
    assert ui._ttl("macro") - ui._age("macro|('2016',)") == pytest.approx(300, abs=5)


def test_une_fiche_demande_tout_ensemble_et_une_seule_fois(monkeypatch):
    """La page attend la réponse déjà en route au lieu de la commander une deuxième fois."""
    import threading
    import time

    import ui
    from core import market

    calls, started = [], threading.Event()

    def slow(missing, labels, group):
        calls.append(sorted(missing))
        started.set()
        time.sleep(0.2)
        quotes = {s: market.Quote(s, s, group, "%", 10.0, 9.0, None) for s in missing}
        for symbol, quote in quotes.items():
            ui.SYMBOL_QUOTES.put(f"{group}|{symbol}", quote)
        return quotes

    monkeypatch.setattr(ui, "_fetch_symbols", slow)
    monkeypatch.setitem(ui.LIVE, "on", True)
    symbols = ("AVANCE1", "AVANCE2")
    ui.prepare(("voisines-essai", lambda: ui.load_symbol_quotes(symbols, {}, "Essai")))
    assert started.wait(2)
    assert set(ui.load_symbol_quotes(symbols, {}, "Essai")) == set(symbols)
    assert calls == [["AVANCE1", "AVANCE2"]]


def test_rien_en_avance_pendant_les_tests(monkeypatch):
    import ui

    monkeypatch.setitem(ui.LIVE, "on", False)
    ui.prepare(("jamais", lambda: (_ for _ in ()).throw(AssertionError("ne doit pas partir"))))
    assert "avance|jamais" not in ui._BEHIND
