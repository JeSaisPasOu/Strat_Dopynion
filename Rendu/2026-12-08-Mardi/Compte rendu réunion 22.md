# Compte rendu de réunion - 22

## Début de journée

## Projet Compétition de Royaume

## Informations générales

- **Date :** 8 décembre 2026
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

- Présentation de **4 nouvelles cartes** ajoutées au pool de jeu (*Or maudit*, *Récolte*, *Pie voleuse*, *Ville portuaire*).
- Analyse des mécaniques détaillées et des implications stratégiques pour le bot.
- Identification du point critique technique à corriger immédiatement concernant le calcul de l'économie en début de partie.

## Notes brutes

- cartes : or maudit, 3 cuivres demarrage de la partie, un cuivre est remplacé par un or maudit. Si acheté sa prends une malediction. A voir si c'est interressant de le prendre en debut de game pour faire rapidement le deck
- Recolte : 5 cuivres Pioche 4 cartes. On compte le nb de types de carte differents, on les defausse et on recupere le nb de carte en lien avec le nb de types differents qu'on avait
- pie voleuse : 4 cuivres + une carte et + une action. Jouer jusqu'a tomber sur une carte tresore ca s'arrete. (carte gratuite à jouer)
- Ville portuaire : ressemble à village (coute 4 cuivre) on recoit lequivalent de 2 cartes

## Réponses & Échanges

### Nouvelles Cartes Actives & Mécaniques

Aucune autre modification de règle générale n'a été apportée depuis la séance précédente.

| Carte | Coût | Type / Fonction | Effet & Mécaniques détaillées |
| :--- | :---: | :--- | :--- |
| **Or maudit** *(Cursed Gold)* | Non achetable *(4 affiché)* | Trésor de départ *(automatique)* | Vaut **3 Cuivres** (comme un Or classique). Au démarrage de la partie, **un des 7 Cuivres de départ est remplacé par un Or maudit**. À chaque fois que cette carte est jouée/dépensée, le joueur reçoit une carte **Malédiction**. |
| **Récolte** *(Harvest)* | 5 | Action *(automatique)* | Dévoile/pioche **4 cartes** du deck, compte le nombre de cartes aux **noms différents**, les défausse, puis permet d'en piocher autant que le nombre de noms différents trouvés (entre 1 et 4 cartes, généralement 2 ou 3). |
| **Pie voleuse** *(Magpie)* | 4 | Action *(automatique)* | **+1 Carte, +1 Action**. Pioche la carte du dessus du deck : si c'est un **Trésor**, elle va en main ; sinon, elle est défaussée et le joueur gagne une nouvelle **Pie voleuse** depuis la réserve. |
| **Ville portuaire** *(Port)* | 4 | Action *(automatique)* | **+1 Carte, +2 Actions** (équivalent à un *Village*). À l'achat, le joueur en reçoit **deux exemplaires** pour le prix d'un seul achat (revient à 2 cuivres par carte). |

### Impacts Stratégiques & Points de Vigilance Technique

- **Point critique technique — Détection de l'Or maudit (*Cursed Gold*) :**
  - Comme cette carte n'a pas le même nom que le Cuivre ou l'Or classique, il est impératif de vérifier comment le bot calcule la monnaie disponible en main.
- **Arbitrage stratégique autour de l'Or maudit :**
  - Accélère fortement l'économie dès l'ouverture (permettant d'acheter de l'Or dès le tour 1 ou 2), mais pollue rapidement le deck en Malédictions si l'on ne dispose pas de cartes d'épuration (*Chapelle*, *Cave*, etc.).
  - Particulièrement rentable dans une stratégie **Jardins** (où le volume total de cartes rapporte des points) ou en fin de partie lorsque les piles d'Or classiques sont épuisées.
- **Exploitation de la Pie voleuse (*Magpie*) :**
  - Carte « gratuite » à jouer (consomme 1 action mais en rend 1) qui s'auto-alimente tant qu'il reste des exemplaires en stock. Permet d'accélérer l'épuisement d'une pile de la réserve pour déclencher prématurément la fin de partie (règle des 3 piles vides).
- **Équilibre Ville portuaire (*Port*) & Récolte (*Harvest*) :**
  - *Ville portuaire* offre un excellent générateur d'actions à coût réduit et synergise avec *Jardins*, mais il faut veiller à ne pas saturer le deck d'actions sans pioche suffisante derrière.
  - *Récolte* est efficace dans un deck diversifié, mais perd en intérêt dans un deck très épuré comportant peu de noms de cartes différents.

## Questions restantes à clarifier avec le client

- Aucune question en suspens à l'issue de cette réunion.

## Décisions & Plan d'action

| Action | Responsable | Échéance |
| :--- | :--- | :--- |
| Vérifier et mettre à jour immédiatement le calcul des ressources en main pour inclure **Or maudit** (*Cursed Gold* = +3 cuivres) | Adam Alves / Guillaume Befre | Immédiat |
| Intégrer les 4 nouvelles cartes (*Or maudit*, *Récolte*, *Pie voleuse*, *Ville portuaire*) dans le dictionnaire et le moteur d'actions du bot | Guillaume Befre / Erwan Menard | Fin de matinée |
| Ajuster le système de scoring dynamique (gestion du risque de Malédiction lié à l'Or maudit, synergie Chapelle/Jardins, rush 3 piles via Pie voleuse) | Pierre Dejean / Erwan Menard | Aujourd'hui |
| Compte rendu avant et après réunion | Erwan Menard | Au fur et à mesure |
| Avancement cahier des charges | Guillaume Befre / Erwan Menard | Au fur et à mesure |

## Signatures

| Pierre Dejean | Erwan Menard | Guillaume Befre | Adam Alves | Le Client |
| :--- | :--- | :--- | :--- | :--- |
| — | — | — | — | — |