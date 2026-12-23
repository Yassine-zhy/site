"""Page « Quiz » : tester son vocabulaire de la finance à partir du glossaire."""

import random

import streamlit as st

import showpieces
import theme
from core import storage
from core.glossary import GLOSSARY, SECTIONS
from core.quiz import make_quiz, streak, verdict
from theme import esc
from ui import current_user, end_page

user = current_user()  # None : visiteur non connecté (il joue, mais son meilleur score n'est pas enregistré)
state = st.session_state


def start(count: int, sections: list[str]) -> None:
    """Callback « Commencer » : un nouveau quiz, tiré au hasard."""
    state.quiz = make_quiz(count, seed=random.randrange(1_000_000), sections=sections or None)
    state.quiz_index, state.quiz_answers = 0, []


def answer(choice: str) -> None:
    state.quiz_answers.append(choice)


def next_question() -> None:
    state.quiz_index += 1
    if state.quiz_index == len(state.quiz) and user:  # fin du quiz : on garde le meilleur score
        score = sum(given == q.answer for given, q in zip(state.quiz_answers, state.quiz))
        best = storage.get_setting(user, "quiz_best", {"score": 0, "total": 0})
        if best["total"] == 0 or score / len(state.quiz) > best["score"] / best["total"]:
            storage.set_setting(user, "quiz_best", {"score": score, "total": len(state.quiz)})
        storage.set_setting(user, "quiz_played", storage.get_setting(user, "quiz_played", 0) + 1)


def again(questions: list) -> None:
    """Callback : les questions ratées seulement, leurs réponses dans un autre ordre."""
    for question in questions:
        random.shuffle(question.choices)
    state.quiz, state.quiz_index, state.quiz_answers = questions, 0, []


def restart() -> None:
    for key in ("quiz", "quiz_index", "quiz_answers"):
        state.pop(key, None)


theme.page_header("Teste ton vocabulaire", f"Teste ton vocabulaire de la finance : une définition, quatre propositions. "
                  f"{len(GLOSSARY)} termes à découvrir.", eyebrow="Quiz", accent="de la finance.", art="quiz")

st.html(showpieces.STYLE)
if "quiz" not in state:  # étape 66 : la première question attend déjà le visiteur
    start(10, [])

# --- Les réglages : rubriques et nombre de questions -------------------------------------------------
with st.container(horizontal=True, vertical_alignment="center", gap="small"):
    with st.popover("Choisir les rubriques", icon=":material/tune:"):
        sections = st.pills("Rubriques (aucune : toutes)", SECTIONS, selection_mode="multi")
        count = st.segmented_control("Nombre de questions", [5, 10, 15], default=10,
                                     format_func=lambda n: f"{n} questions")
        st.button("Commencer", type="primary", icon=":material/play_arrow:", on_click=start,
                  args=(count or 10, sections), width="stretch")
    if user:
        best, played = storage.get_setting(user, "quiz_best"), storage.get_setting(user, "quiz_played", 0)
        if best:
            st.caption(f"Ton meilleur score : {best['score']}/{best['total']}, {played} quiz {'joués' if played > 1 else 'joué'}.")
    else:
        st.caption("Connecte-toi pour enregistrer ton meilleur score.")

quiz, index, answers = state.quiz, state.quiz_index, state.quiz_answers

# --- Résultats -------------------------------------------------------------------------------------
if index >= len(quiz):
    score = sum(given == q.answer for given, q in zip(answers, quiz))
    st.html(
        '<div class="fv-kpis">'
        f'<div class="fv-kpi"><div class="fv-kpi-label">Ton score</div>'
        f'<div class="fv-kpi-value">{score} / {len(quiz)}</div><div class="fv-kpi-sub">{esc(verdict(score, len(quiz)))}'
        "</div></div></div>"
    )
    mistakes = [(given, q) for given, q in zip(answers, quiz) if given != q.answer]
    if mistakes:
        theme.section("À revoir", f"{len(mistakes)} erreur{'s' if len(mistakes) > 1 else ''}")
        items = "".join(
            f"<dt>{esc(q.answer)}<small>{esc(q.section)}</small></dt>"
            f"<dd>{esc(GLOSSARY[q.answer][1])}<br><span class='fv-quiz-wrong'>Ta réponse : {esc(given)}</span></dd>"
            for given, q in mistakes
        )
        st.html(theme.card(f'<dl class="fv-gloss">{items}</dl>'))
    with st.container(horizontal=True, gap="small"):
        if mistakes:
            many = len(mistakes) > 1
            st.button("Refaire mes erreurs" if many else "Refaire mon erreur", type="primary", icon=":material/replay:", on_click=again,
                      args=([q for _, q in mistakes],))
        st.button("Nouveau quiz", type="secondary" if mistakes else "primary", icon=":material/shuffle:", on_click=restart)
    end_page()

# --- Une question ----------------------------------------------------------------------------------
question = quiz[index]
answered = len(answers) > index
st.progress(index / len(quiz), text=f"Question {index + 1} sur {len(quiz)}, {question.section}")
st.html(f'<section class="sp-ask"><p>{esc(question.definition)}</p></section>')

# Une ligne de hauteur fixe au-dessus des cartes : la consigne, puis le verdict et le bouton pour continuer. Rien ne bouge
# quand on répond, et la suite est toujours sous les yeux.
with st.container(key="fvquizbar", horizontal=True, vertical_alignment="center"):
    if not answered:
        st.html('<p class="sp-hint">Quel terme correspond à cette définition ?'
                '<span class="sp-keys"> Au clavier : <kbd>A</kbd> <kbd>B</kbd> <kbd>C</kbd> <kbd>D</kbd></span></p>')
    else:
        last = index + 1 == len(quiz)
        st.button("Voir mon score" if last else "Question suivante", type="primary",
                  icon=":material/flag:" if last else ":material/arrow_forward:", on_click=next_question)
        correct = answers[index] == question.answer
        run = streak(answers[:index + 1], quiz)
        praise = f"Bonne réponse, {run} d'affilée !" if run > 1 else "Bonne réponse !"
        st.html(f'<p class="fv-quiz-feedback {"is-right" if correct else "is-wrong"}">'
                + (praise if correct else f"Raté : la bonne réponse était « {esc(question.answer)} ».")
                + "</p>")

with st.container(key="fvcards"):
    for position, choice in enumerate(question.choices):
        if not answered:
            st.button(choice, key=f"choice_{index}_{position}", on_click=answer, args=(choice,), width="stretch")
        else:
            # Les cartes se retournent : la bonne en vert, la mauvaise choisie en rouge (écrit aussi, pas la couleur seule),
            # et au dos la définition de chaque terme
            kind = "is-right" if choice == question.answer else "is-wrong" if choice == answers[index] else ""
            mark = "✓ Bonne réponse" if kind == "is-right" else "✗ Ta réponse" if kind == "is-wrong" else "ABCD"[position]
            st.html(f'<div class="sp-face {kind}"><i>{mark}</i><b>{esc(choice)}</b><p>{esc(GLOSSARY[choice][1])}</p></div>')

st.button("Passer à un autre quiz", type="tertiary", on_click=restart)
