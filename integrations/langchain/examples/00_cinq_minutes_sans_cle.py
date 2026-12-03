#!/usr/bin/env python3
"""Cinq minutes, aucune cle, aucun fournisseur, aucun reseau.

    pip install langchain-neomundi
    python 00_cinq_minutes_sans_cle.py

🟢 **Ce que vous obtenez en le lancant** : un releve, par appel de modele, de
ce que votre application a reellement produit -- le modele, le decompte de
jetons tel que le fournisseur l'a declare, la latence observee, et **le refus
explicite** quand un decompte n'a pas ete declare.

🔴 **Ce que vous n'obtenez PAS, et c'est dit exprès** : une mesure NeoMundi.
Aucun score, aucun signal, aucun verdict. Ce script **capture et prepare**.
`prepared` vous montre exactement la charge qui serait soumise, pour que vous
sachiez ce que vous confieriez **avant** de le confier.

⚠ Le modele est un faux modele de `langchain_core`, pour que ce fichier tourne
sans cle de fournisseur. Branchez le votre a la place : rien d'autre ne change.
"""

from __future__ import annotations

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from langchain_neomundi import NeoMundiCallbackHandler

# 🔴 Aucune cle. Aucun `base_url`. `submit=False` suffit, et rien ne sortira
# de ce processus -- ni socket, ni credit.
handler = NeoMundiCallbackHandler(submit=False)


def appeler(message: AIMessage, question: str) -> None:
    """Un appel de modele, avec le handler attache, comme chez vous.

    ⚠ `ls_model_name` est la metadonnee que LangChain pose lui-meme pour un
    vrai modele de chat. On la pose ici parce que le faux modele n'en declare
    aucune -- avec `ChatOpenAI` ou tout autre, elle arrive toute seule.
    """
    modele = GenericFakeChatModel(messages=iter([message]))
    modele.invoke(
        question,
        config={"callbacks": [handler], "metadata": {"ls_model_name": "gpt-4o-mini"}},
    )


# 1. Un appel dont le fournisseur DECLARE son decompte de jetons.
appeler(
    AIMessage(
        content="Paris.",
        usage_metadata={"input_tokens": 11, "output_tokens": 3, "total_tokens": 14},
    ),
    "Quelle est la capitale de la France ?",
)

# 2. Un appel ou le fournisseur n'en declare AUCUN. 🔴 Rien n'est estime.
appeler(AIMessage(content="Lyon est une ville francaise."), "Parle-moi de Lyon.")

print(handler.summary())
print()
print("La charge qui SERAIT soumise, pour le premier appel :")
for cle, valeur in (handler.outcomes[0].prepared or {}).items():
    print(f"   {cle:<20} {valeur}")
print()
print("⚠ `prompt_length` et `response_length` sont des LONGUEURS.")
print("   Le texte de vos prompts ne quitte jamais votre processus ici,")
print("   et il n'entre pas dans cette charge.")
