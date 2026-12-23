"""Le brief : une édition du jour rédigée automatiquement, à lire en deux minutes ou à télécharger."""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from datetime import date, timedelta

from core import analytics
from core.models import Article

# Les instruments cités dans le brief, dans l'ordre de la phrase : symbole -> (nom dans une phrase, nom court pour un
# tableau). Wall Street d'abord (le premier marché du monde), l'Europe (l'Euro Stoxx 50), le Japon, puis les matières
# premières, le bitcoin et le change.
HEADLINE_INSTRUMENTS = {
    "^GSPC": ("le S&P 500", "S&P 500"),
    "^STOXX50E": ("l'Euro Stoxx 50", "Euro Stoxx 50"),
    "^N225": ("le Nikkei", "Nikkei 225"),
    "BZ=F": ("le pétrole Brent", "Pétrole Brent"),
    "GC=F": ("l'or", "Or"),
    "BTC-USD": ("le bitcoin", "Bitcoin"),
    "EURUSD=X": ("l'euro face au dollar", "EUR/USD"),
}
# Les marchés d'actions qui ouvrent la phrase, avec leur lieu : « Séance de baisse à Wall Street : … », puis
# « En Europe, … ; à Tokyo, … ». Le premier marché connu donne la tonalité de la séance.
SENTENCE_STOCKS = {"^GSPC": "à Wall Street", "^STOXX50E": "en Europe", "^N225": "à Tokyo"}


def fr_pct(value: float) -> str:
    """« 0,95 % » (sans signe : le verbe dit le sens)."""
    return f"{abs(value):.2f}".replace(".", ",") + " %"


def verb(change: float) -> str:
    """Le verbe qui décrit une variation : « gagne », « cède », « est stable »."""
    if change >= 1.5:
        return "s'envole de"
    if change > 0.05:
        return "gagne"
    if change <= -1.5:
        return "chute de"
    if change < -0.05:
        return "cède"
    return "est stable"


def market_sentence(changes: dict[str, float]) -> str:
    """Résume la séance en une ou deux phrases à partir des variations du jour ({symbole: variation en %}).

    Exemple : « Séance de baisse à Wall Street : le S&P 500 perd 2,91 %. En Europe, l'Euro Stoxx 50 gagne 0,40 % ; à
    Tokyo, le Nikkei cède 0,30 %. Par ailleurs, le pétrole Brent gagne 1,20 %, l'or … et le bitcoin … »
    Sans le S&P 500, la phrase commence par le premier marché d'actions connu.
    """
    known = {s: c for s, c in changes.items() if s in HEADLINE_INSTRUMENTS}
    if not known:
        return ""

    def clause(symbol: str) -> str:
        name, _ = HEADLINE_INSTRUMENTS[symbol]
        change = known[symbol]
        action = verb(change)
        return f"{name} {action}" + ("" if action == "est stable" else f" {fr_pct(change)}")

    def listing(clauses: list[str]) -> str:
        return ", ".join(clauses[:-1]) + (" et " if len(clauses) > 1 else "") + clauses[-1]

    stocks = [symbol for symbol in SENTENCE_STOCKS if symbol in known]
    parts = []
    if stocks:
        lead, *rest = stocks
        change = known[lead]
        mood = "hausse" if change > 0.05 else "baisse" if change < -0.05 else "stabilité"
        parts.append(f"Séance de {mood} {SENTENCE_STOCKS[lead]} : {clause(lead)}.")
        if rest:
            where = {"^STOXX50E": "en Europe", "^N225": "à Tokyo"}
            second = " ; ".join(f"{where[s]}, {clause(s)}" for s in rest)
            parts.append(f"{second[0].upper()}{second[1:]}.")
    others = [clause(symbol) for symbol in HEADLINE_INSTRUMENTS if symbol in known and symbol not in SENTENCE_STOCKS]
    if others:
        parts.append(f"{'Par ailleurs' if parts else 'Sur les marchés'}, {listing(others)}.")
    sentence = " ".join(parts)
    return sentence[0].upper() + sentence[1:]


@dataclass
class Brief:
    """Le contenu du brief, sous forme de données simples (facile à afficher, à tester et à exporter)."""

    date_label: str
    market: str
    headlines: list[tuple[str, str, str, str]] = field(default_factory=list)  # (rubrique, titre, source, lien)
    topics: list[tuple[str, int, int]] = field(default_factory=list)  # (sujet, dépêches récentes, avant)
    companies: list[tuple[str, str]] = field(default_factory=list)  # (entreprise, variation formatée)
    agenda: list[tuple[str, str]] = field(default_factory=list)  # (date formatée, événement)
    word: tuple[str, str] | None = None  # (terme, définition)

    def to_markdown(self, site_url: str | None = None, unsubscribe: str = "") -> str:
        """Le brief au format Markdown : un fichier texte lisible partout (et joli sur GitHub ou Notion).
        Pour le texte d'un e-mail, `site_url` (vide si l'adresse du site est inconnue) ajoute la façon de ne plus le
        recevoir, avec le lien des réglages quand on le connaît. `unsubscribe` : le lien de désabonnement d'un abonné
        sans compte, qui remplace celui des réglages."""
        lines = [f"# FinVeille · Le brief du {self.date_label}", "", "## Les marchés", "", self.market or "—", ""]
        if self.headlines:
            lines += ["## À la une", ""] + [f"- **{rubric}** · [{title}]({url}) ({source})"
                                            for rubric, title, source, url in self.headlines] + [""]
        if self.topics:
            lines += ["## Les sujets qui montent", ""] + [f"- {term} : {count} dépêches en 24 h"
                                                          for term, count, _ in self.topics] + [""]
        if self.companies:
            lines += ["## Mes entreprises", ""] + [f"- {name} : {change}" for name, change in self.companies] + [""]
        if self.agenda:
            lines += ["## Agenda", ""] + [f"- {day} · {event}" for day, event in self.agenda] + [""]
        if self.word:
            lines += ["## Le mot du jour", "", f"**{self.word[0]}** : {self.word[1]}", ""]
        lines += ["---", "Brief rédigé automatiquement par FinVeille à partir de sources publiques. "
                  "Ce n'est pas un conseil en investissement."]
        if site_url is not None:
            where = unsubscribe or (f"{site_url}/settings (Réglages, rubrique Notifications par e-mail)" if site_url
                                    else "Réglages, rubrique Notifications par e-mail")
            lines.append(f"Pour ne plus recevoir ce brief : {where}.")
        return "\n".join(lines)

    def to_html(self, site_url: str = "", unsubscribe: str = "") -> str:
        """Le brief en HTML pour un e-mail : styles écrits dans chaque balise (les messageries ignorent souvent
        les feuilles de style), une seule colonne de 600 pixels, lisible sur téléphone. `unsubscribe` : le lien de
        désabonnement d'un abonné sans compte, qui remplace celui des réglages."""
        esc = html.escape
        font = "font-family:Arial,Helvetica,sans-serif;color:#0f1724"
        muted = "font-family:Arial,Helvetica,sans-serif;color:#5b6677;font-size:13px"

        def title(text: str) -> str:
            return f'<h2 style="{font};font-size:16px;margin:26px 0 8px;border-top:1px solid #e4e8ee;padding-top:16px">{esc(text)}</h2>'

        def items(rows: list[str]) -> str:
            return '<ul style="padding-left:18px;margin:0">' + "".join(
                f'<li style="{font};font-size:15px;line-height:1.5;margin:0 0 8px">{row}</li>' for row in rows) + "</ul>"

        parts = [
            '<div style="max-width:600px;margin:0 auto;padding:24px 20px;background:#ffffff">',
            f'<p style="{font};font-size:12px;letter-spacing:1px;text-transform:uppercase;color:#1f4ed8;margin:0">'
            f"FinVeille · le brief</p>",
            f'<h1 style="{font};font-size:24px;margin:6px 0 4px">{esc(self.date_label.capitalize())}</h1>',
            title("Les marchés"),
            f'<p style="{font};font-size:16px;line-height:1.55;margin:0">{esc(self.market or "—")}</p>',
        ]
        if self.headlines:
            parts += [title("À la une"), items([
                f'<b>{esc(rubric)}</b> · <a href="{esc(url)}" style="color:#1f4ed8">{esc(headline)}</a> '
                f'<span style="{muted}">({esc(source)})</span>'
                for rubric, headline, source, url in self.headlines])]
        if self.topics:
            parts += [title("Les sujets qui montent"),
                      items([f"{esc(term)} <span style='{muted}'>· {count} dépêches en 24 h</span>"
                             for term, count, _ in self.topics])]
        if self.companies:
            parts += [title("Mes entreprises"), items([f"{esc(name)} : <b>{esc(change)}</b>"
                                                       for name, change in self.companies])]
        if self.agenda:
            parts += [title("Agenda"), items([f"<b>{esc(day)}</b> · {esc(event)}" for day, event in self.agenda])]
        if self.word:
            parts += [title("Le mot du jour"),
                      f'<p style="{font};font-size:15px;line-height:1.5;margin:0"><b>{esc(self.word[0])}</b> : '
                      f"{esc(self.word[1])}</p>"]
        link = f' · <a href="{esc(site_url)}" style="color:#1f4ed8">Ouvrir FinVeille</a>' if site_url else ""
        link_style = 'style="color:#1f4ed8"'
        if unsubscribe:
            settings = f'<a href="{esc(unsubscribe)}" {link_style}>Me désabonner en un clic</a>'
        elif site_url:
            settings = (f'<a href="{esc(site_url)}/settings" {link_style}>Réglages, rubrique Notifications '
                        "par e-mail</a>")
        else:
            settings = "Réglages, rubrique Notifications par e-mail"
        parts += [f'<p style="{muted};margin-top:28px;border-top:1px solid #e4e8ee;padding-top:12px">Brief rédigé '
                  f"automatiquement à partir de sources publiques, sans conseil en investissement{link}. Pour ne plus "
                  f"le recevoir : {settings}.</p></div>"]
        return "".join(parts)


def front_page(recent: list[Article], categories: dict[str, str]) -> list[tuple[str, Article, int]]:
    """Dans chaque rubrique, l'histoire reprise par le plus de sources : (rubrique, article, autres sources). Un même
    rendez-vous (la Banque du Canada, la Fed…) n'occupe pas deux rubriques à la fois, même raconté en deux langues."""
    page, told = [], set()
    for key, label in categories.items():
        ranked = analytics.most_covered([a for a in recent if a.category == key], recent)
        if ranked:
            article, echoes = next((item for item in ranked if not analytics.events(item[0].title) & told), ranked[0])
            told |= analytics.events(article.title)
            page.append((label, article, echoes))
    return page


def upcoming_events(calendars: dict[str, dict], names: dict[str, str], today: date,
                    days: int = 45) -> list[tuple[date, str]]:
    """Les résultats et détachements de dividende à venir dans les `days` prochains jours, par date."""
    agenda = []
    for symbol, calendar in calendars.items():
        for key, event in [("earnings", "publie ses résultats"), ("ex_dividend", "détache son dividende")]:
            day = calendar.get(key)
            if day and today <= day <= today + timedelta(days=days):
                agenda.append((day, f"{names.get(symbol, symbol)} {event}"))
    return sorted(agenda)
