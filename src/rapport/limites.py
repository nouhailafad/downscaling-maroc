"""Les six limites écrites dans chaque rapport. Le code les ajoute : aucun modèle de langage ne peut les oublier."""
from __future__ import annotations

LIMITES = (
    "ERA5 est une réanalyse : un modèle corrigé par des observations, pas des mesures directes de stations.",
    "La correction suppose que les erreurs des modèles restent les mêmes dans le futur.",
    "Un seul membre par modèle est utilisé : la variabilité naturelle du climat n'est pas mesurée.",
    "La grille de 0,25° ne crée pas de détail réel : les modèles mondiaux ont des cases d'environ 80 à 250 km.",
    "L'intervalle affiché décrit l'ensemble des simulations. Ce n'est pas une probabilité, et l'accord des modèles n'est pas une preuve.",
    "Ce sont des tendances sur vingt ans, pas des prévisions pour une année précise.",
)
UN_SEUL_MODELE = "Un seul modèle mondial est utilisé : ces résultats n'ont ni intervalle ni accord entre modèles."
