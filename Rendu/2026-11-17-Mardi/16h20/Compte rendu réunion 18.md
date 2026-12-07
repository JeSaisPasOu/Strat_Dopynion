Note brute :

# Compte rendu de réunion - 18

## Fin de journée

## Projet Compétition de Royaume

## Informations générales

- **Date :** 7 décembre 2026
- **Heure réunion :** Fin de journée
- **Lieu :** Ynov Campus Bordeaux
- **Absents et excusés :** /
- **Participants :**
  - Pierre Dejean
  - Erwan Menard
  - Guillaume Befre
  - Adam Alves
  - Client

## Ordre du jour & Objectif de la séance

- Bilan des performances comparées entre le bot de test et le bot officiel.
- Identification des difficultés techniques liées aux mises à jour de l'API et des points bloquants.
- Évaluation de la rentabilité des cartes actuelles via l'historique des parties.
- Réflexion sur l'évolution du système de poids (scoring) selon les situations rencontrées en jeu.

## Notes brutes

- Le bot à un meilleur resultat que notre officiel dans un premier temps
- de nombreux problèmes de mise à jour du code dans l'api
- Regarder pour le prochain jour si l'utilisation de nos cartes actuel sont interessante ou non et ajuster en fonction. Regarder l'historique des anciennes parties afin d'etre plus efficace
- Truc bloquant : attendre avoir les stats des parties
- strat : actuellement systeme de poid, envisager des amenagements des points en fonctions de potentielle situations rencontré

## Réponses & Échanges

### Bilan Tournoi & Positionnement

- **Performances encourageantes du bot de test :** Dans un premier temps, le bot de test obtient de meilleurs résultats que notre bot officiel, validant les premières pistes d'ajustement.
- **Instabilité technique :** De nombreux problèmes de mise à jour du code au niveau de l'API ont été rencontrés durant la session, ralentissant le déploiement propre des évolutions.

### Points Bloquants & Analyse des Données

- **Dépendance aux statistiques :** Le principal point bloquant actuel réside dans l'attente de récupération d'un volume suffisant de statistiques de parties pour pouvoir tirer des conclusions fiables.
- **Audit de rentabilité des cartes :** Dès demain, il faudra analyser l'historique des anciennes parties afin d'évaluer si l'utilisation de nos cartes actuelles est réellement pertinente et ajuster nos choix d'achat en conséquence.

### Évolution de la Stratégie (Système de Poids)

- **Approche actuelle :** La prise de décision repose actuellement sur un système de poids attribués aux cartes.
- **Axe d'amélioration :** Envisager des aménagements dynamiques de ces points/poids en fonction des situations spécifiques rencontrées en cours de partie (contexte du plateau, état des piles, attaques adverses, avancement du deck) plutôt qu'une pondération trop statique.

## Questions restantes à clarifier avec le client

- Aucune question en suspens à l'issue de cette réunion.

## Décisions & Plan d'action

| Action | Responsable | Échéance |
| :--- | :--- | :--- |
| Stabiliser le déploiement et corriger les problèmes de mise à jour du code dans l'API | Adam Alves / Guillaume Befre | Prochaine séance |
| Récupérer et compiler les statistiques des parties dès que les données seront disponibles (déblocage de l'analyse) | Adam Alves | Dès disponibilité des stats |
| Auditer l'historique des parties pour évaluer la rentabilité des cartes actuelles et ajuster le pool prioritaire | Pierre Dejean / Erwan Menard | Prochaine séance |
| Concevoir des modificateurs de poids contextuels selon les situations de jeu rencontrées | Pierre Dejean / Erwan Menard | Prochaine séance |
| Compte rendu avant et après réunion | Erwan Menard | Au fur et à mesure |
| Avancement cahier des charges | Guillaume Befre / Erwan Menard | Au fur et à mesure |

## Signatures

| Pierre Dejean | Erwan Menard | Guillaume Befre | Adam Alves | Le Client |
| :--- | :--- | :--- | :--- | :--- |
| — | — | — | — | — |