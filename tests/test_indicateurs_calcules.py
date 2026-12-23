"""Les indicateurs calculés d'après les comptes publiés (étape 67), quand Yahoo refuse sa fiche."""

from datetime import date

import pandas as pd
import pytest

import sheet
from core import company

TODAY = date(2026, 12, 23)
PROFIT, SALES, SHARE = "Net Income Common Stockholders", "Total Revenue", "Diluted EPS"


def frame(days, **rows):
    return pd.DataFrame({pd.Timestamp(day): [values[i] for values in rows.values()] for i, day in enumerate(days)}, index=list(rows))


QUARTERS = frame(["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"],
                 **{PROFIT: [10, 10, 10, 10, 5], SALES: [60, 50, 50, 40, 40], SHARE: [1.0, 1.0, 1.0, 1.0, 0.5]})
BALANCE = frame(["2026-09-30", "2025-09-30"], **{"Common Stock Equity": [300, 100], "Ordinary Shares Number": [10, 11]})


def test_les_indicateurs_suivent_la_methode_de_yahoo():
    found = company.compute_ratios(QUARTERS, None, BALANCE, 80.0, True, TODAY)
    assert found["profitMargins"] == pytest.approx(40 / 200)
    assert found["returnOnEquity"] == pytest.approx(40 / 200)  # la moyenne de 300 et 100
    assert found["revenueGrowth"] == pytest.approx(0.5)  # 60 contre 40 un an plus tôt
    assert found["marketCap"] == 800 and found["trailingPE"] == 20
    assert found["priceToBook"] == pytest.approx(800 / 300)


def test_sans_monnaie_commune_aucun_chiffre_melange_cours_et_comptes():
    found = company.compute_ratios(QUARTERS, None, BALANCE, 80.0, False, TODAY)
    assert set(found) == {"profitMargins", "returnOnEquity", "revenueGrowth"}


def test_deux_publications_par_an_les_comptes_annuels_servent():
    years = frame(["2025-12-31", "2024-12-31"], **{PROFIT: [11, 12], SALES: [80, 100], SHARE: [2.0, 2.2]})
    found = company.compute_ratios(pd.DataFrame(), years, BALANCE, 40.0, True, TODAY)
    assert found["profitMargins"] == pytest.approx(11 / 80) and found["trailingPE"] == 20
    assert found["revenueGrowth"] == pytest.approx(-0.2)


def test_une_entreprise_en_perte_n_a_pas_de_per():
    losing = QUARTERS.copy()
    losing.loc[[PROFIT, SHARE]] *= -1
    assert "trailingPE" not in company.compute_ratios(losing, None, BALANCE, 80.0, True, TODAY)
    assert company.compute_ratios(None, None, None, None, True, TODAY) == {}


def test_un_trimestre_manquant_ou_des_comptes_trop_vieux_ne_comptent_pas():
    assert company.last_year(QUARTERS.drop(columns=[pd.Timestamp("2026-03-31")]), [SALES], TODAY) is None
    assert company.last_year(QUARTERS, [SALES], date(2028, 1, 1)) is None


def test_le_beta_d_une_valeur_deux_fois_plus_nerveuse():
    days = pd.date_range("2021-12-31", periods=60, freq="ME")
    moves = pd.Series([0.02 if i % 3 else -0.03 for i in range(60)], index=days)
    assert company.beta((1 + 2 * moves).cumprod(), (1 + moves).cumprod()) == pytest.approx(2.0, abs=0.01)
    assert company.beta((1 + moves).cumprod()[:12], (1 + moves).cumprod()) is None


def test_la_fiche_garde_les_chiffres_de_yahoo(monkeypatch):
    monkeypatch.setattr(sheet, "_ratios", lambda symbol: {"marketCap": 1.0, "profitMargins": 0.1})
    monkeypatch.setattr(sheet, "load_dividends", lambda symbol: [])
    monkeypatch.setattr(sheet, "load_history", lambda symbol, period: None)
    profile, computed = sheet.with_ratios("X.PA", {"quoteType": "EQUITY", "marketCap": 500.0})
    assert computed and profile["marketCap"] == 500.0 and profile["profitMargins"] == 0.1
    assert sheet.with_ratios("^GSPC", {"quoteType": "INDEX"}) == ({"quoteType": "INDEX"}, False)
