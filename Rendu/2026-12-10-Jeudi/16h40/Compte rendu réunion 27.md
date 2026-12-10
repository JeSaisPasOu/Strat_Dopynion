# Compte rendu de réunion - 27

## Fin de journée

## Projet Compétition de Royaume

## Informations générales

- **Date :** 10 décembre 2026
- **Heure réunion :** 16h40
- **Lieu :** Ynov Campus Bordeaux
- **Absents et excusés :** /
- **Participants :**
  - Pierre Dejean
  - Erwan Menard
  - Guillaume Befre
  - Adam Alves
  - Client

## Ordre du jour & Objectif de la séance

- Bilan final de la compétition et suivi de la lutte pour la 1re place face à l'équipe *4e Empire* (points triplés).
- Présentation de la mécanique de soutien du bot secondaire et bilan rétrospectif du projet (outils IA, difficultés rencontrées).
- Ouverture sur des pistes d'amélioration avancées pour de futurs projets (algorithmes génétiques et programmation génétique).

## Notes brutes

- Mettre en place une linearité sur l'ensemble des games. 
- Travailler sur une startegie encore plus afiné et le bot pour essayer de mettre des baton dans les roues dans les autres groupes.

## Réponses & Échanges

### Situation dans la Compétition

- **Lutte serrée en tête du classement :** L'équipe occupe actuellement la **1re place** avec **20 points Elo** d'avance en début de séance, passant à **30 points** en fin de réunion. L'écart reste très réduit face au principal rival, l'équipe **4e Empire** *(Léo, Astérion, Guillaume, Mathis)*, qui déploie une stratégie très proche de la nôtre.
- **Enjeu de la dernière journée (Points triplés) :** Les points attribués sur cette journée finale comptent **triple ($\times 3$)**, maintenant un fort suspense jusqu'à la clôture du tournoi.
- **Gel des modifications majeures :** Aucun changement structurel majeur n'est plus nécessaire sur le bot ; l'issue des matchs repose désormais principalement sur la qualité des mains de départ durant les 4 à 5 premiers tours et la régularité (*linéarité*) du déroulement des parties.

### Mécanique du Bot Secondaire & Bilan Technique

- **Comportement adaptatif du bot de soutien :** Le bot secondaire a été programmé pour épauler le compte principal de manière dynamique :
  - Il accumule des richesses et joue son jeu tout en veillant à ne jamais dépasser le score du bot principal lorsque celui-ci est en tête.
  - Si un concurrent direct prend la 1re place, le bot secondaire repasse en mode offensif normal pour le freiner et le dépasser, avant de ralentir à nouveau pour laisser le compte principal reprendre la tête.
- **Facteurs clés de succès :** Le couplage d'un script d'extraction de logs avec une analyse assistée par IA (calcul des taux de réussite, détection des faiblesses et identification des decks adverses qui nous contrent) s'est révélé déterminant pour affiner et équilibrer nos pondérations.
- **Rétrospective sur les difficultés :** L'adaptation aux cartes piégeuses et aux *Malédictions* a été complexe en début de parcours, pénalisant temporairement nos scores malgré une architecture saine. Une seule chute notable au classement a eu lieu en début de projet suite à un bug de fonction, corrigé en une journée.

### Pistes d'Amélioration Évoquées (Perspectives & Futurs Projets)

- **Algorithmes génétiques :** Le client a suggéré d'utiliser des algorithmes génétiques pour optimiser automatiquement les poids attribués aux cartes (sélection des meilleurs bots, croisement des paramètres et mutations aléatoires sur plusieurs générations) plutôt que de les calibrer manuellement.
- **Programmation génétique :** Une approche encore plus poussée consisterait à laisser l'algorithme modifier et assembler directement des portions de code de manière aléatoire afin de faire émerger de nouvelles règles ou stratégies inédites.

## Questions restantes à clarifier avec le client

- Aucune question en suspens à l'issue de cette réunion.

## Décisions & Plan d'action

| Action | Responsable | Échéance |
| :--- | :--- | :--- |
| Maintenir la surveillance des bots (principal + soutien) jusqu'à la clôture officielle des scores ($\times 3$) sans introduire de code risqué | Équipe Dev | Fin de compétition |
| Finaliser le bilan technique et l'archivage des logs / statistiques de fin de tournoi | Adam Alves / Guillaume Befre | Clôture du projet |
| Finaliser la rédaction et la mise au propre de l'ensemble des comptes rendus et du cahier des charges | Erwan Menard / Guillaume Befre | Clôture du projet |

## Signatures

| Pierre Dejean | Erwan Menard | Guillaume Befre | Adam Alves | Le Client |
| :--- | :--- | :--- | :--- | :--- |
| — | — | — | — | — |