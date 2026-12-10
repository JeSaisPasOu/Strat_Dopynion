# Compte rendu de réunion - 25

## Début de journée

## Projet Compétition de Royaume

## Informations générales

- **Date :** 10 décembre 2026
- **Heure réunion :** 9h30
- **Lieu :** Ynov Campus Bordeaux
- **Absents et excusés :** /
- **Participants :**
  - Pierre Dejean
  - Erwan Menard
  - Guillaume Befre
  - Adam Alves
  - Client

## Ordre du jour & Objectif de la séance

- Présentation de **2 nouvelles cartes** ajoutées au pool de jeu (*Champ de foire* et *Platine*).
- Analyse des mécaniques détaillées et des implications stratégiques (accélération économique et diversification du deck).
- Validation de l'absence d'autres modifications de règles et planification des ajustements du bot.

## Notes brutes

- Champs de foir : coute 6 cuivres, si on a 15 cartes differentes, ca oermet de recuperer 6 cuivres. Il compte egalement la carte champs de foir comme une carte
- Platine : elle coute 9 cuivre et permet d'avoir 5 cuivres

## Réponses & Échanges

### Nouvelles Cartes Actives & Mécaniques

Hormis ces deux ajouts, aucune autre modification n'est prévue dans les règles du jeu.

| Carte | Coût (cuivre) | Type / Fonction | Effet & Mécaniques détaillées |
| :--- | :---: | :--- | :--- |
| **Champ de foire** *(Fairgrounds)* | 6 | Rapporte **2 Points de Victoire par tranche de 5 types de cartes différents** possédés dans son deck à la fin de la partie. Chaque exemplaire rapporte ce total et compte lui-même comme un type de carte différent. |
| **Platine** *(Platinum)* | 9 | Trésor | Génère **5 pièces** d'achat lors du tour. Réserve limitée à **12 exemplaires** au début de la partie. |

### Impacts Stratégiques & Points de Vigilance

- **Rentabilité du Champ de foire (*Fairgrounds*) :**
  - Contrairement aux cartes Victoire classiques, sa valeur évolue en cours de partie. Dès lors que le deck atteint **15 types de cartes différents** (seuil vite atteint en cumulant trésors, malédictions, actions et cartes victoire), chaque exemplaire rapporte **6 Points de Victoire**, devenant ainsi plus rentable qu'une *Province* (coût 8) pour un coût d'achat inférieur (coût 6).
- **Accélération économique via le Platine (*Platinum*) :**
  - Offre un pouvoir d'achat massif permettant d'acquérir rapidement des *Provinces* (8) ou des *Colonies* (11), même avec une petite main.
  - Son ajout favorise fortement les stratégies d'accumulation rapide de trésors (« Big Money ») : un bot concurrent (« 30 lignes de Python ») a d'ailleurs fortement grimpé au classement en achetant massivement des Platines.
  - **Attention au stock limité :** Avec seulement **12 Platines** en réserve, il faut réagir rapidement pour ne pas se faire distancer sur l'économie en milieu de partie.

## Questions restantes à clarifier avec le client

- Aucune question en suspens à l'issue de cette réunion.

## Décisions & Plan d'action

| Action | Responsable | Échéance |
| :--- | :--- | :--- |
| Intégrer les cartes **Platine** (valeur +5 pièces) et **Champ de foire** dans le moteur et le calculateur de ressources du bot | Adam Alves / Guillaume Befre | Immédiat |
| Implémenter le comptage dynamique du nombre de types de cartes uniques dans le deck pour évaluer la valeur réelle du **Champ de foire** (priorisation dès que 10-15 types sont atteints) | Adam Alves | Matinée |
| Ajuster le système de scoring pour prioriser l'achat de **Platine** dès que le budget de 9 pièces est atteint (et contrer les stratégies d'accumulation rapide adverses) | Pierre Dejean / Erwan Menard | Matinée |
| Compte rendu avant et après réunion | Erwan Menard | Au fur et à mesure |
| Avancement cahier des charges | Guillaume Befre / Erwan Menard | Au fur et à mesure |

## Signatures

| Pierre Dejean | Erwan Menard | Guillaume Befre | Adam Alves | Le Client |
| :--- | :--- | :--- | :--- | :--- |
| — | — | — | — | — |