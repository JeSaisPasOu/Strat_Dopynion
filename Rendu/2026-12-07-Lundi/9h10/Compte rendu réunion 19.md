# Compte rendu de réunion - 19

## Début de journée

## Projet Compétition de Royaume

## Informations générales

- **Date :** 7 décembre 2026
- **Heure réunion :** Matinée
- **Lieu :** Ynov Campus Bordeaux
- **Absents et excusés :** /
- **Participants :**
  - Pierre Dejean
  - Erwan Menard
  - Guillaume Befre
  - Adam Alves
  - Client

## Ordre du jour & Objectif de la séance

- Présentation des changements majeurs sur les règles générales (stocks de Points de Victoire et nouvelle condition de fin de partie).
- Intégration de **5 nouvelles cartes** et identification des endpoints API associés.
- Adaptation de la stratégie du bot face à l'allongement de la durée des parties et points techniques sur les serveurs.

## Réponses & Échanges

### Changements des Règles Générales

- **Augmentation des stocks de Points de Victoire :** Au démarrage de la partie, toutes les piles de cartes Points de Victoire (*Domaines*, *Duchés*, *Provinces*) ainsi que les *Malédictions* sont désormais **multipliées par 5** dans la réserve.
- **Nouvelle condition de fin de partie :** En plus de l'épuisement des *Provinces* (ou de 3 piles de la réserve), le fait de **vider la pile des nouvelles cartes *Colonie*** déclenche également la fin immédiate de la partie.

### Nouvelles Cartes Ajoutées & Endpoints API Associés

| Carte | Coût (cuivre) | Fonction / Endpoint | Effet & Mécaniques |
| :--- | :---: | :--- | :--- |
| **Maître artisan** *(Artificer)* | 5 | `/discard_card_from_hand` puis `/choose_card_to_receive_in_deck` | **+1 Carte, +1 Action, +1 Cuivre** (bon d'achat). Permet de défausser autant de cartes que souhaité de sa main pour recevoir en échange une carte coûtant **exactement le nombre de cartes défaussées**, placée directement sur le **dessus de la pioche**. |
| **Colonie** *(Colony)* | 11 | Victoire *(automatique)* | Vaut **10 Points de Victoire**. Présente en autant d'exemplaires que les *Provinces* (également multipliée par 5). Vider sa pile met fin à la partie. |
| **Marquis** *(Marquis)* | 6 | `/discard_card_from_hand` *(en boucle si > 10 cartes)* | **+1 Achat**. Pioche autant de cartes que le joueur en possède actuellement en main (doublant sa main). Si le total dépasse **10 cartes** en main après pioche, il faut défausser jusqu'à n'en garder que 10. |
| **Braconnier** *(Poacher)* | 4 | `/discard_card_from_hand` *(selon piles vides)* | **+1 Carte, +1 Action, +1 Cuivre** (bon d'achat). Oblige à défausser **1 carte de sa main pour chaque pile vide** de la réserve. |
| **Renouvellement** *(Remake)* | 4 | `/trash_card_from_hand` puis `/choose_card_to_receive_in_discard` *(x2)* | **À résoudre 2 fois :** Écarte (*trash*) une carte de sa main pour recevoir en échange une carte coûtant **exactement 1 Cuivre de plus** que la carte écartée (si aucune carte de cette valeur n'est disponible, rien n'est reçu). |

### Impacts Stratégiques & Points Techniques

- **Allongement significatif des parties :** La multiplication par 5 des stocks de Points de Victoire allonge considérablement la durée des matchs. Le *rush* rapide vers la fin de partie n'est plus viable ; il devient indispensable de construire un **moteur de deck solide et performant dès le début (*early game*)** pour tenir sur la durée.
- **Rentabilité accrue de l'Or :** Les parties étant plus longues, investir rapidement dans les cartes **Or** devient beaucoup plus rentable pour accélérer son économie et atteindre le palier des **11 Cuivres** requis pour acheter des *Colonies*.
- **Environnement serveur & Classement :** Le serveur de test tourne désormais avec le même code que le serveur officiel. Le classement évoluera un peu moins vite en raison de l'allongement des parties.
- **Point de vigilance technique :** Un bug d'affichage (lié notamment à la taille importante de la pile de *Malédictions*) est à surveiller et corriger.

## Questions restantes à clarifier avec le client

- Aucune question en suspens à l'issue de cette réunion.

## Décisions & Plan d'action

| Action | Responsable | Échéance |
| :--- | :--- | :--- |
| Vérifier et adapter la gestion des 5 nouvelles cartes sur les endpoints existants (`discard_card_from_hand`, `trash_card_from_hand`, `choose_card_to_receive_in_deck`, `choose_card_to_receive_in_discard`) | Adam Alves / Guillaume Befre | Immédiat |
| Surveiller et corriger le bug d'affichage lié au volume de la pile de Malédictions | Guillaume Befre | Aujourd'hui |
| Refondre la stratégie vers un jeu long terme : abandonner le rush rapide, prioriser l'achat d'**Or** en *early/mid game* et cibler les **Colonies** (11 cuivres) | Pierre Dejean / Erwan Menard | Aujourd'hui |
| Compte rendu avant et après réunion | Erwan Menard | Au fur et à mesure |
| Avancement cahier des charges | Guillaume Befre / Erwan Menard | Au fur et à mesure |

## Signatures

| Pierre Dejean | Erwan Menard | Guillaume Befre | Adam Alves | Le Client |
| :--- | :--- | :--- | :--- | :--- |
| — | — | — | — | — |