"""Moteur de décision commun de Toulousain V9.2 (règles des réunions 19 et 22).

Réunion 22 : Or maudit dans le deck de départ (remplace un Cuivre, vaut 3 mais
donne une Malédiction quand il est dépensé), Récolte, Pie voleuse, Ville
portuaire. Le moteur dépense l'Or maudit EN DERNIER : il ne coûte une
Malédiction que si l'achat en a besoin, ce que le bot évalue à chaque achat.


Changements de règles pris en compte :
  * piles Victoire (Domaine, Duché, Province, Colonie) et Malédictions x5 ;
  * Colonie (coût 11, 10 PV) : vider sa pile termine la partie ;
  * nouvelles cartes Royaume : Maître artisan (ARTIFICER), Marquis (MARQUIS),
    Braconnier (POACHER), Renouvellement (REMAKE).

Principe de la stratégie V8 : chaque achat est évalué en « points » (10 points
= 1 point de victoire) avec un modèle simple d'espérance :

    valeur = 10 * PV(carte)
           + 10 * tirages_restants * (C * (apport_par_tirage - densité_deck)
                                      + PV_par_jeu)

- ``tirages_restants`` : nombre de fois où la carte achetée reviendra en main
  d'ici la fin estimée de la partie (dépend de la taille du deck et de
  l'horizon) ;
- ``apport_par_tirage`` : pièces équivalentes apportées quand la carte est en
  main (un Or = 3, un Laboratoire = 2 cartes piochées, un Domaine = 0...) ;
- ``densité_deck`` : pièces moyennes d'une carte du deck (ce que la nouvelle
  carte « remplace ») ;
- ``C`` : conversion pièces -> PV.

Conséquence : en début de partie longue (beaucoup de tirages restants) l'Or,
le Platine et les bonnes cartes moteur dominent ; quand l'horizon se
rapproche, les Colonies puis les Provinces / Duchés deviennent les meilleurs
achats. L'horizon est estimé à partir de la vitesse de vidage des piles.

Le deck est ESTIMÉ à partir du deck initial, des achats, des gains et des
destructions observés ; les cartes adverses ne sont pas inventées.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace
from math import comb, log, prod
from typing import Any, Mapping

from dopynion.cards import Card
from dopynion.data_model import CardName


def carte(*noms: str):
    for nom in noms:
        valeur = getattr(CardName, nom, None)
        if valeur is not None:
            return valeur
    return None


def unique(*noms):
    return tuple(dict.fromkeys(x for x in noms if x is not None))


CHAPEL = carte('CHAPEL', 'CHAPELLE')
MINE = carte('MINE')
MONEYLENDER = carte('MONEYLENDER', 'MONEY_LENDER')
REMODEL = carte('REMODEL', 'REMODELATION')
SWAP = carte('SWAP')
FEAST = carte('FEAST')
COLONY = carte('COLONY')
PLATINUM = carte('PLATINUM')
ARTIFICER = carte('ARTIFICER')
MARQUIS = carte('MARQUIS')
POACHER = carte('POACHER')
REMAKE = carte('REMAKE')
PORT = carte('PORT')
MAGPIE = carte('MAGPIE')
HARVEST = carte('HARVEST')
HIRELING = carte('HIRELING')
CURSEDGOLD = carte('CURSEDGOLD')
WITCH = carte('WITCH')
CURSE = carte('CURSE')
COPPER = carte('COPPER')
SILVER = carte('SILVER')
GOLD = carte('GOLD')
ESTATE = carte('ESTATE')
DUCHY = carte('DUCHY')
PROVINCE = carte('PROVINCE')
GARDENS = carte('GARDENS')
FAIRGROUNDS = carte('FAIRGROUNDS')

# Les noms optionnels sont récupérés dynamiquement : pas d'AttributeError sur
# une ancienne version de la bibliothèque.
VILLAGES = unique(carte('VILLAGE'), carte('FARMINGVILLAGE'), carte('FESTIVAL'), PORT)
CONTINUATIONS = unique(*VILLAGES, carte('LABORATORY'), carte('MARKET'),
                       carte('DISTANTSHORE'), carte('CELLAR'), SWAP,
                       POACHER, ARTIFICER, MAGPIE)
ACTIONS_CONNUES = unique(*CONTINUATIONS, CHAPEL, MINE, MONEYLENDER, REMODEL, REMAKE,
    WITCH, carte('BANDIT'), HIRELING, carte('COUNCILROOM'),
    carte('LIBRARY'), carte('SMITHY'), MARQUIS, carte('MILITIA'), carte('FORTUNETELLER'),
    carte('MAGNATE'), carte('ADVENTURER'), carte('BUREAUCRAT'), HARVEST,
    carte('WORKSHOP'), carte('CHANCELLOR'), carte('WOODCUTTER'), FEAST)
TERMINALES = tuple(c for c in ACTIONS_CONNUES if c not in CONTINUATIONS)
VICTOIRES = unique(COLONY, PROVINCE, DUCHY, ESTATE, GARDENS, FAIRGROUNDS)
TRESORS = unique(COPPER, SILVER, GOLD, PLATINUM, CURSEDGOLD)
CARTES_STRATEGIE = unique(*VICTOIRES, *TRESORS, *ACTIONS_CONNUES)
MORTES = unique(*VICTOIRES, CURSE)

PV = {COLONY: 10, PROVINCE: 6, DUCHY: 3, ESTATE: 1, CURSE: -1,
      carte('DISTANTSHORE'): 2}

# ---------------------------------------------------------------------------
# Paramètres du modèle (calibrés avec simulateur_local.py)
# ---------------------------------------------------------------------------
CONVERSION = 0.70          # PV gagnés par pièce supplémentaire et par tirage
CROISSANCE_DECK = 1.15     # cartes ajoutées au deck par tour (moyenne)
DUREE_COLONIE = 36         # (ancien a priori, gardé pour compatibilité)
# Durée moyenne MESURÉE (journal du 8/12, 603 vraies parties) selon le nombre
# de joueurs : nos tours jusqu'à la fin de la partie (2 j : 82, 3 j : 66, 4 j : 47).
DUREE_REELLE = {2: 80, 3: 65, 4: 48}
POIDS_VITESSE_RECENTE = 0.5  # vitesse de vidage : récente (8 tours) vs moyenne
# Réglés en rejouant tour par tour les 141 parties V9.1 du journal (8/12) :
# l'erreur moyenne d'horizon en début de partie passe de -21/-14/-9 tours
# (2/3/4 joueurs) à -9/-6/-5,5, sans dégrader la fin de partie.
RAMPE_EMPIRIQUE = 40         # tours pour passer de l'a priori à la vitesse des piles
HORIZON_MAX = 95.0
DUREE_CLASSIQUE = 22       # durée a priori sans Colonie (ancienne règle)
VALEUR_ACHAT_SUPP = 0.35   # pièces équivalentes d'un +1 Achat


# Deck de départ : 6 Cuivres + 1 Or maudit (réunion 22) + 3 Domaines.
# Si la bibliothèque ne connaît pas l'Or maudit : 7 Cuivres comme avant.
DECK_DEPART = ({COPPER: 6, CURSEDGOLD: 1, ESTATE: 3} if CURSEDGOLD is not None
               else {COPPER: 7, ESTATE: 3})


def _nom(c: Any) -> str:
    return getattr(c, 'name', str(c).upper())


def nombre(mapping: Mapping | None, c) -> int:
    if c is None or mapping is None:
        return 0
    try:
        return max(0, int(mapping.get(c, 0)))
    except (AttributeError, ValueError, TypeError):
        return 0


def proprietes(c):
    try:
        return Card.class_(c)
    except (AttributeError, TypeError, KeyError, ValueError):
        return Card


def cout(c) -> int:
    obj = proprietes(c)
    try:
        return int(obj.cost) if obj is not Card else 10**6
    except (AttributeError, TypeError, ValueError):
        return 10**6


def argent(c) -> int:
    try:
        return max(0, int(getattr(proprietes(c), 'money', 0)))
    except (AttributeError, TypeError, ValueError):
        return 0


def est_action(c) -> bool:
    return c in ACTIONS_CONNUES and bool(getattr(proprietes(c), 'is_action', False))


def quantites(obj) -> dict:
    return dict(getattr(obj, 'quantities', {}) or {})


# Cartes piochées par une action (la carte jouée quitte la main).
_PIOCHE = {
    'LABORATORY': 2, 'MARKET': 1, 'VILLAGE': 1, 'PORT': 1, 'POACHER': 1,
    'ARTIFICER': 1, 'MAGPIE': 1.5, 'DISTANTSHORE': 2, 'FARMINGVILLAGE': 1,
    'SMITHY': 3, 'COUNCILROOM': 4, 'WITCH': 2, 'LIBRARY': 2.5, 'MARQUIS': 4.3,
    'HARVEST': 3, 'MAGNATE': 2, 'HIRELING': 1, 'SWAP': 1,
}


@dataclass(frozen=True)
class Contexte:
    tour: int = 1
    stock: Mapping = field(default_factory=dict)
    main: Mapping = field(default_factory=dict)
    achats: Mapping = field(default_factory=dict)
    gains: Mapping = field(default_factory=dict)
    detruits: Mapping = field(default_factory=dict)
    observation: Mapping = field(default_factory=dict)
    provinces: int = 8
    piles_vides: int = 0
    joueurs_actifs: int = 2
    actions: int = 1
    achats_restants: int = 1
    budget: int = 0
    # Hirelings jouées : elles restent en jeu, hors du paquet à mélanger.
    hirelings_jouees: int = 0
    # Notre score moins le meilleur score adverse (scores publics de /play).
    score_relatif_connu: float | None = None
    # Mode soutien (bot test, V9.3) : notre score moins celui du compte allié,
    # et avance de l'allié sur le meilleur des AUTRES joueurs. None = pas d'allié.
    ecart_allie: float | None = None
    avance_allie: float | None = None
    provinces_adverses_estimees: int = 0
    # Stock observé au premier /play : sert à mesurer la vitesse de vidage.
    stock_initial: Mapping = field(default_factory=dict)
    # Stock observé environ 8 tours plus tôt et nombre de tours écoulés depuis :
    # donne la vitesse RÉCENTE de vidage de chaque pile.
    stock_ancien: Mapping = field(default_factory=dict)
    tours_depuis_ancien: int = 0

    # ----------------------------------------------------------- fin de partie
    @property
    def colonies_en_jeu(self) -> bool:
        return COLONY is not None and (nombre(self.stock_initial, COLONY) > 0
                                        or nombre(self.stock, COLONY) > 0)

    @property
    def colonies(self) -> int:
        return nombre(self.stock, COLONY)

    @property
    def fin_proche(self) -> bool:
        return self.tours_restants <= 3

    def _tours_avant_vide(self) -> dict:
        """Tours estimés avant qu'une pile se vide, au rythme observé."""
        resultat = {}
        tour = max(1, self.tour)
        for c, init in self.stock_initial.items():
            init = int(init)
            reste = nombre(self.stock, c)
            if init <= 0:
                continue
            if reste == 0:
                resultat[c] = 0.0
                continue
            vitesse = max(0, init - reste) / tour
            if self.stock_ancien and self.tours_depuis_ancien >= 3:
                avant = nombre(self.stock_ancien, c) if c in self.stock_ancien else reste
                recente = max(0, avant - reste) / self.tours_depuis_ancien
                # Une pile qui ne bouge plus ne finira pas la partie de sitôt.
                vitesse = POIDS_VITESSE_RECENTE * recente + (1 - POIDS_VITESSE_RECENTE) * vitesse
            resultat[c] = reste / vitesse if vitesse > 0 else float('inf')
        return resultat

    @property
    def tours_restants(self) -> float:
        """Horizon approximatif (nombre de nos tours avant la fin)."""
        if '_horizon' in self.__dict__:
            return self.__dict__['_horizon']
        valeur = self._calcul_horizon()
        object.__setattr__(self, '_horizon', valeur)
        return valeur

    def _calcul_horizon(self) -> float:
        if self.colonies_en_jeu:
            duree = DUREE_REELLE.get(self.joueurs_actifs, DUREE_REELLE[4])
        else:
            duree = DUREE_CLASSIQUE - 2.5 * max(0, self.joueurs_actifs - 2)
        a_priori = max(3.0, duree - self.tour)
        vides = self._tours_avant_vide()
        if not vides:
            # Pas de stock initial connu : Provinces et piles vides seulement.
            if self.piles_vides >= 2 or self.provinces <= 1:
                return 1.5
            if self.piles_vides == 1 or self.provinces <= 3:
                return min(a_priori, 3.2)
            return a_priori
        piles = sorted(vides.values())
        fin_piles = piles[2] if len(piles) >= 3 else float('inf')
        fin = min(fin_piles, vides.get(PROVINCE, float('inf')),
                  vides.get(COLONY, float('inf')) if self.colonies_en_jeu else float('inf'))
        # Le rythme observé est bruité en début de partie : mélange avec l'a priori.
        poids = min(1.0, max(0.0, (self.tour - 2) / RAMPE_EMPIRIQUE))
        horizon = poids * min(fin, HORIZON_MAX) + (1 - poids) * a_priori
        nb_vides = sum(1 for p in piles if p == 0)
        if nb_vides >= 2:
            restant = [p for p in piles if p > 0]
            # Fin = première des piles restantes à se vider, au rythme observé
            # (V9.1 : plus de « 1,5 tour » automatique dès qu'une pile est
            # petite : dans les vraies parties, la 3e pile restait souvent
            # intacte 20 tours et le bot achetait des Domaines pour rien).
            horizon = min(horizon, max(1.0, restant[0]) if restant else 1.0)
        if 0 < nombre(self.stock, PROVINCE) <= 2:
            horizon = min(horizon, 2.0)
        if self.colonies_en_jeu and 0 < self.colonies <= 2:
            horizon = min(horizon, 2.0)
        return max(1.0, min(HORIZON_MAX, horizon))

    # ------------------------------------------------------------------- deck
    @property
    def deck(self) -> Counter:
        if '_deck' in self.__dict__:
            return self.__dict__['_deck']
        cards = Counter()
        cards.update(DECK_DEPART)
        cards.update({k: int(v) for k, v in self.achats.items() if int(v) > 0})
        cards.update({k: int(v) for k, v in self.gains.items() if int(v) > 0})
        if PORT is not None and nombre(self.achats, PORT):
            cards[PORT] += nombre(self.achats, PORT)  # Port : 2 cartes par achat
        cards.subtract({k: int(v) for k, v in self.detruits.items() if int(v) > 0})
        if HIRELING is not None:
            cards[HIRELING] -= min(max(0, self.hirelings_jouees), max(0, cards[HIRELING]))
        for k in list(cards):
            cards[k] = max(0, cards[k])
        for k, v in self.observation.items():
            cards[k] = max(cards[k], int(v))
        for k, v in self.main.items():
            cards[k] = max(cards[k], int(v))
        cards = +cards
        object.__setattr__(self, '_deck', cards)
        return cards

    def copies(self, c) -> int:
        return nombre(self.deck, c)

    def acquis(self, c) -> int:
        debut = DECK_DEPART.get(c, 0)
        bonus = nombre(self.achats, c) if c == PORT else 0
        return max(0, debut + nombre(self.achats, c) + nombre(self.gains, c)
                   + bonus - nombre(self.detruits, c))

    @property
    def taille(self) -> int:
        return max(1, sum(self.deck.values()))

    @property
    def terminales(self) -> int:
        return sum(self.copies(c) for c in TERMINALES if c != HIRELING)

    @property
    def villages(self) -> int:
        return sum(self.copies(c) for c in VILLAGES)

    @property
    def pioches(self) -> int:
        return sum(self.copies(c) for c in ACTIONS_CONNUES if _PIOCHE.get(_nom(c), 0) >= 1)

    @property
    def tresors(self) -> int:
        return sum(self.copies(c) for c in TRESORS)

    @property
    def monnaie_deck(self) -> float:
        return sum(self.copies(c) * argent(c) for c in TRESORS)

    @property
    def monnaie_main(self) -> float:
        return sum(nombre(self.main, c) * argent(c) for c in TRESORS)

    @property
    def densite(self) -> float:
        """Pièces moyennes apportées par une carte du deck (tirage simple)."""
        bonus = 0.0
        for c, n in self.deck.items():
            if c in ACTIONS_CONNUES:
                bonus += n * float(getattr(proprietes(c), 'more_money', 0) or 0)
        return (self.monnaie_deck + bonus) / self.taille

    @property
    def puissance_main_moyenne(self) -> float:
        return self.taille_main * self.densite

    @property
    def taille_main(self) -> float:
        """Taille moyenne d'une main, pioches des actions comprises."""
        extra = float(min(self.hirelings_jouees, self.acquis(HIRELING))) if HIRELING else 0.0
        d = self.taille
        for c, n in self.deck.items():
            if c in ACTIONS_CONNUES:
                pioche = _PIOCHE.get(_nom(c), 0)
                extra += n * max(0, pioche - 1) * 5 / d * 0.8
        return 5 + min(6.0, extra)

    @property
    def croissance(self) -> float:
        """Cartes ajoutées à notre deck par tour (observé, au moins le modèle)."""
        depart = sum(DECK_DEPART.values())
        return max(CROISSANCE_DECK, (self.taille - depart) / max(1, self.tour))

    @property
    def economies_ameliorees(self) -> int:
        return self.copies(SILVER) + self.copies(GOLD) + self.copies(PLATINUM)

    def probabilite_pioche(self, c, main_taille: int = 5) -> float:
        n, k = self.taille, self.copies(c)
        if k <= 0:
            return 0.0
        tirages = min(n, max(0, int(main_taille)))
        return 1.0 - prod((n - k - i) / (n - i) for i in range(tirages)) if n > tirages and n-k>=tirages else 1.0

    def tirages_restants(self) -> float:
        """Nombre de fois où une carte achetée maintenant sera piochée."""
        d = float(self.taille + 1)
        h = self.taille_main
        horizon = self.tours_restants
        # Une carte achetée part en défausse : attendre le prochain mélange.
        delai = d / (2 * h)
        utile = max(0.0, horizon - 0.5 - delai)
        if utile <= 0:
            return 0.0
        g = CROISSANCE_DECK
        return (h / g) * log((d + g * utile) / d)


def chance_achat_avec_tresors(deck: Mapping, minimum: int = 8, cartes: int = 5) -> float:
    """P(atteindre minimum pièces en tirant cartes sans remise) — signal simple."""
    cuivre = nombre(deck, COPPER)
    argent_ = nombre(deck, SILVER)
    or_ = nombre(deck, GOLD)
    total = max(0, sum(max(0, int(v)) for v in deck.values()))
    autres = max(0, total - cuivre - argent_ - or_)
    tirages = min(total, max(0, cartes))
    if tirages == 0: return 0.0
    denom = comb(total, tirages)
    favorable = 0
    for a in range(min(cuivre,tirages)+1):
        for b in range(min(argent_,tirages-a)+1):
            for c in range(min(or_,tirages-a-b)+1):
                d = tirages-a-b-c
                if d > autres or a + 2*b + 3*c < minimum: continue
                favorable += comb(cuivre,a)*comb(argent_,b)*comb(or_,c)*comb(autres,d)
    return favorable / denom if denom else 0.0


def seuil_cuivre(ctx: Contexte) -> int:
    """Nombre minimal de Cuivres à garder (évite un deck sans trésor)."""
    argent_, or_ = ctx.copies(SILVER), ctx.copies(GOLD) + 2*ctx.copies(PLATINUM)
    if or_ >= 2 or (or_ >= 1 and argent_ >= 2) or argent_ >= 4:
        return 0
    if or_ >= 1 or argent_ >= 2:
        return 3
    return 4 if argent_ >= 1 else 5


# ---------------------------------------------------------------------------
# Profil d'une carte : pièces équivalentes quand elle est en main
# ---------------------------------------------------------------------------
def _collision(ctx: Contexte) -> float:
    """Probabilité qu'une terminale ajoutée ne puisse pas être jouée."""
    autres = ctx.terminales
    if autres <= 0:
        return 0.0
    h = ctx.taille_main
    q = autres * (h - 1) / (ctx.taille + 1)
    q *= max(0.15, 1 - ctx.villages / (autres + 1))
    return min(0.85, q)


def _part_morte(ctx: Contexte) -> float:
    return sum(ctx.copies(c) for c in MORTES) / ctx.taille


def apport_par_tirage(c, ctx: Contexte) -> tuple[float, float]:
    """(pièces équivalentes, PV relatifs par jeu) quand la carte est piochée."""
    d = ctx.densite
    nom = _nom(c)
    if c in TRESORS:
        return float(argent(c)), 0.0
    if c not in ACTIONS_CONNUES:
        return 0.0, 0.0  # Victoire / Malédiction : carte morte
    n_adv = max(1, ctx.joueurs_actifs - 1)
    tardif = ctx.tours_restants < 6
    achat = VALEUR_ACHAT_SUPP * (2.5 if tardif else 1.0)
    pv = 0.0
    p = _PIOCHE.get(nom, 0) * d
    if nom == 'LABORATORY': v = p + 0.15
    elif nom == 'MARKET': v = p + 1 + achat
    elif nom == 'FESTIVAL': v = 2 + achat
    elif nom == 'MAGPIE':
        # +1 carte +1 action, puis la carte du dessus va en main si c'est un trésor.
        part_tresor = ctx.tresors / ctx.taille
        moy_tresor = ctx.monnaie_deck / max(1, ctx.tresors)
        v = d + part_tresor * moy_tresor
    elif nom == 'HARVEST':
        v = d * noms_differents(ctx, 4)
    elif nom in ('VILLAGE', 'PORT', 'FARMINGVILLAGE', 'SWAP',
                 'DISTANTSHORE', 'SMITHY', 'LIBRARY'):
        v = p
    elif nom == 'POACHER':
        v = p + 1 - 0.35 * min(3, ctx.piles_vides)
    elif nom == 'ARTIFICER':
        v = p + 1 + 0.4 + 1.5 * _part_morte(ctx)
    elif nom == 'CELLAR':
        v = 4 * _part_morte(ctx) * d
    elif nom == 'COUNCILROOM': v = p + achat; pv = -0.15 * n_adv
    elif nom == 'MARQUIS': v = p + achat
    elif nom == 'MAGNATE':
        v = d * 5 * ctx.tresors / ctx.taille
    elif nom == 'WITCH':
        v = p
        if nombre(ctx.stock, CURSE) > 0:
            pv = 1.0 + (0.6 if ctx.tours_restants > 10 else 0.2)
    elif nom == 'MILITIA': v = 2; pv = 0.25
    elif nom == 'FORTUNETELLER': v = 2; pv = 0.2
    elif nom == 'BANDIT':
        v = 0.0
        if nombre(ctx.stock, GOLD) > 0:
            v = 1.6 if ctx.tours_restants > 8 else 0.4
        pv = 0.15 * n_adv
    elif nom == 'BUREAUCRAT':
        v = 0.8 if ctx.tours_restants > 8 else 0.2
        pv = 0.1 * n_adv
    elif nom == 'WOODCUTTER': v = 2 + achat
    elif nom == 'CHANCELLOR': v = 2
    elif nom == 'ADVENTURER':
        moy = ctx.monnaie_deck / max(1, ctx.tresors)
        v = 2 * moy - 0.3
    elif nom == 'WORKSHOP': v = 0.9 if ctx.tours_restants > 8 else 0.2
    elif nom == 'MONEYLENDER':
        v = 2.0 if ctx.copies(COPPER) > seuil_cuivre(ctx) else 0.0
    elif nom == 'MINE': v = 1.2 if ctx.tours_restants > 6 else 0.6
    else:
        v = 0.0
    return v, pv


def noms_differents(ctx: Contexte, tirage: int = 4) -> float:
    """Espérance du nombre de noms différents parmi `tirage` cartes du deck."""
    n = ctx.taille
    if n <= 0:
        return 1.0
    total = 0.0
    for k in ctx.deck.values():
        absent = 1.0
        for i in range(min(tirage, n)):
            absent *= max(0.0, (n - k - i) / (n - i))
        total += 1 - absent
    return max(1.0, total)


def cout_malediction(ctx: Contexte) -> float:
    """Perte (points, 10 = 1 PV) causée par une Malédiction de plus dans le deck."""
    if nombre(ctx.stock, CURSE) <= 0 and ctx.stock:
        return 0.0
    n = ctx.tirages_restants()
    return 10 * (1 + n * CONVERSION * ctx.densite)


def noms_distincts(ctx: Contexte) -> int:
    """Noms de cartes différents possédés (le moteur compte aussi les cartes en jeu)."""
    noms = set(ctx.deck)
    if HIRELING is not None and ctx.acquis(HIRELING) > 0:
        noms.add(HIRELING)  # les Hirelings jouées restent en jeu
    return len(noms)


def valeur_champ_de_foire(ctx: Contexte) -> int:
    """PV d'un Champ de foire de plus : 2 PV par tranche de 5 noms différents
    (le Champ de foire compte lui-même comme un nom)."""
    d = noms_distincts(ctx) + (0 if ctx.copies(FAIRGROUNDS) else 1)
    return 2 * (d // 5)


def bonus_nouveau_nom(c, ctx: Contexte) -> int:
    """PV gagnés par nos Champs de foire si c est un nom de carte nouveau."""
    if FAIRGROUNDS is None or not ctx.copies(FAIRGROUNDS) or ctx.copies(c):
        return 0
    d = noms_distincts(ctx)
    return 2 * ctx.copies(FAIRGROUNDS) * ((d + 1) // 5 - d // 5)


def malus_nom_perdu(c, ctx: Contexte) -> int:
    """PV perdus par nos Champs de foire si on détruit la dernière copie de c."""
    if FAIRGROUNDS is None or not ctx.copies(FAIRGROUNDS) or ctx.copies(c) != 1:
        return 0
    d = noms_distincts(ctx)
    return 2 * ctx.copies(FAIRGROUNDS) * (d // 5 - (d - 1) // 5)


def valeur_ajout(c, ctx: Contexte) -> float:
    """Valeur (10 points = 1 PV) d'ajouter une copie de c au deck."""
    n = ctx.tirages_restants()
    d = ctx.densite
    if c == GARDENS:
        taille_finale = ctx.taille + ctx.croissance * ctx.tours_restants
        vp = taille_finale // 10
    elif c == FAIRGROUNDS:
        vp = valeur_champ_de_foire(ctx)
    else:
        vp = PV.get(c, 0)
    v, pv_jeu = apport_par_tirage(c, ctx)
    if c in TERMINALES:
        q = _collision(ctx)
        v *= (1 - q)
        pv_jeu *= (1 - q)
    # Chaque carte ajoutée augmente de 1/10 PV chacun de nos Jardins.
    jardins = ctx.copies(GARDENS) if GARDENS is not None else 0
    # Champ de foire : un NOUVEAU nom de carte peut faire passer un palier de 5.
    foire = 10 * bonus_nouveau_nom(c, ctx) if c != FAIRGROUNDS else 0
    return 10 * vp + jardins + foire + 10 * n * (CONVERSION * (v - d) + pv_jeu)


def _cartes_mortes(ctx: Contexte) -> int:
    return (ctx.copies(ESTATE) + ctx.copies(CURSE)
            + max(0, ctx.copies(COPPER) - seuil_cuivre(ctx)))


def _fin_si_achat(c, ctx: Contexte) -> bool:
    """L'achat de c termine-t-il la partie immédiatement ?"""
    if nombre(ctx.stock, c) != 1:
        return False
    if c in (PROVINCE, COLONY):
        return True
    return ctx.piles_vides >= 2


def valeur_achat(c, ctx: Contexte) -> float:
    """Valeur d'achat (10 points = 1 PV), recalculée à chaque décision."""
    if c is None or nombre(ctx.stock, c) <= 0 or cout(c) > ctx.budget:
        return float('-inf')
    if c not in CARTES_STRATEGIE or c == carte('CURSEDGOLD'):
        return float('-inf')
    if ctx.ecart_allie is not None:
        return _valeur_achat_soutien(c, ctx)
    # Ne jamais terminer la partie en étant derrière (ou à égalité).
    if _fin_si_achat(c, ctx) and ctx.score_relatif_connu is not None:
        if ctx.score_relatif_connu + PV.get(c, 0) <= 0:
            return float('-inf')
    if c == COPPER:
        return -10.0 if ctx.densite >= 0.95 else min(5.0, valeur_ajout(c, ctx))
    score = _valeur_achat_brute(c, ctx)
    if score != float('-inf') and _fin_si_achat(c, ctx):
        # Cet achat termine la partie : on ne le fait que si on reste devant
        # (vérifié plus haut), et alors c'est le meilleur coup possible.
        ecart = ctx.score_relatif_connu
        if ecart is not None and ecart + PV.get(c, 0) > 0:
            score = max(score, 0.0) + 300
    return score


def _pv_immediats(c, ctx: Contexte) -> float:
    """PV que l'achat de c ajoute tout de suite à notre score public."""
    if c == GARDENS:
        return (ctx.taille + 1) // 10
    if c == FAIRGROUNDS:
        return valeur_champ_de_foire(ctx)
    return PV.get(c, 0) + bonus_nouveau_nom(c, ctx)


def _valeur_achat_soutien(c, ctx: Contexte) -> float:
    """Mode soutien : le bot test ne passe jamais devant le compte allié et
    ne termine la partie que si l'allié est seul en tête."""
    pv = _pv_immediats(c, ctx)
    # Jamais égaler ni dépasser l'allié (les Jardins comptent aussi).
    if pv > 0 and ctx.ecart_allie + pv >= 0:
        return float('-inf')
    if GARDENS is not None and ctx.copies(GARDENS) and (ctx.taille + 1) % 10 == 0:
        # Une carte de plus ferait gagner 1 PV à chacun de nos Jardins.
        if ctx.ecart_allie + pv + ctx.copies(GARDENS) >= 0:
            return float('-inf')
    if _fin_si_achat(c, ctx):
        if ctx.avance_allie is None or ctx.avance_allie <= 0:
            return float('-inf')
        brut = 0.0 if c == COPPER else _valeur_achat_brute(c, ctx)
        return max(brut, 0.0) + 300
    if c == COPPER:
        return -10.0 if ctx.densite >= 0.95 else min(5.0, valeur_ajout(c, ctx))
    return _valeur_achat_brute(c, ctx)


def _valeur_achat_brute(c, ctx: Contexte) -> float:
    if c in TRESORS or c in VICTOIRES:
        return valeur_ajout(c, ctx)

    copies = ctx.acquis(c) if c == HIRELING else ctx.copies(c)
    if c == HIRELING:
        # +1 carte à chaque tour jusqu'à la fin, une fois jouée.
        attente = ctx.taille / ctx.taille_main + 1
        tours = max(0.0, ctx.tours_restants - attente)
        return 10 * CONVERSION * ctx.densite * tours * (0.85 ** copies) - 5
    if c == CHAPEL:
        dechets = _cartes_mortes(ctx)
        if copies > 0 or ctx.tour > 8 or dechets < 4 or ctx.tours_restants < 15:
            return -100.0
        return 25 + 5 * min(8, dechets) - 3 * ctx.tour
    if c == REMAKE:
        dechets = ctx.copies(ESTATE) + ctx.copies(CURSE)
        dechets += max(0, ctx.copies(COPPER) - seuil_cuivre(ctx)) * 0.5
        if copies > 0 or ctx.tours_restants < 12:
            return -100.0
        return 10 + 6 * min(6, dechets) - 2 * ctx.tour
    if c == REMODEL:
        if copies or ctx.tours_restants < 8:
            return -100.0
        return 15 + 3 * min(6, ctx.copies(ESTATE) + ctx.copies(CURSE))
    if c == FEAST:
        return 15.0 if ctx.tours_restants > 10 else -50.0
    if c == MONEYLENDER and (copies or ctx.copies(CHAPEL)):
        return -100.0

    score = valeur_ajout(c, ctx)
    # Cartes Action : rendements décroissants (mains saturées).
    score -= 6 * max(0, copies - 2)
    if c in VILLAGES:
        besoin = max(0, ctx.terminales - ctx.villages - 1)
        score += min(40, 14 * besoin)
        if besoin == 0 and _nom(c) in ('VILLAGE', 'FARMINGVILLAGE', 'PORT'):
            score -= 15
    if c == PORT and nombre(ctx.stock, PORT) >= 2:
        score *= 1.6  # deux Ports reçus pour un achat
    if c == MARQUIS and copies >= 2:
        score -= 15  # plusieurs Marquis se gênent (terminal, main plafonnée à 10)
    if c == MINE and copies:
        score -= 30
    return score


# ---------------------------------------------------------------------------
# Choix de l'action à jouer
# ---------------------------------------------------------------------------
def _taille(m: Mapping) -> int:
    return sum(max(0, int(v)) for v in m.values())


def valeur_remake(c, ctx: Contexte) -> float:
    """Écarter c avec Renouvellement puis recevoir une carte coûtant +1."""
    base = valeur_destruction(c, ctx)
    cibles = [x for x in CARTES_STRATEGIE
              if nombre(ctx.stock, x) > 0 and cout(x) == cout(c) + 1]
    gain = max((valeur_gain(x, ctx) for x in cibles), default=0.0)
    return base + max(0.0, gain)


def valeur_action(c, ctx: Contexte) -> float:
    if c is None or not est_action(c) or nombre(ctx.main, c) <= 0 or ctx.actions <= 0:
        return float('-inf')
    n_actions = sum(nombre(ctx.main, k) for k in ACTIONS_CONNUES)
    n_terminales = sum(nombre(ctx.main, k) for k in TERMINALES)
    bonus_actions = 2 if c in VILLAGES else 1 if c in CONTINUATIONS else 0
    score = 35 + 6*bonus_actions
    # Avec une seule Action, jouer d'abord ce qui rend des actions.
    if c in CONTINUATIONS and n_actions >= 2 and ctx.actions <= max(1, n_terminales):
        score += 28
    if c in VILLAGES:
        score += 22 if n_terminales > 0 else 3
        if ctx.actions >= n_actions: score -= 12
    if c == carte('LABORATORY'): score += 25
    if c == POACHER: score += 24
    if c == PORT: score += 20
    if c == MAGPIE:
        score += 22
        # Une Pie voleuse reçue peut vider sa pile (3e pile vide = fin).
        if (ctx.piles_vides >= 2 and nombre(ctx.stock, MAGPIE) == 1
                and ctx.score_relatif_connu is not None and ctx.score_relatif_connu <= 0):
            return float('-inf')
    if c == carte('MARKET'): score += 18
    if c == carte('FESTIVAL'): score += 23
    if c == ARTIFICER:
        score += 12  # après les pioches (plus de choix), avant les terminales
    if c == carte('CELLAR'):
        score += 11 + 2*sum(nombre(ctx.main, x) for x in VICTOIRES)
    d = max(0.6, ctx.densite)
    main_apres = _taille(ctx.main) - 1
    if c == MARQUIS:
        # Pioche autant que la main (plafonnée à 10) + 1 Achat : à jouer en
        # dernier, quand la main est la plus grande.
        pioche = max(0, min(main_apres, 10 - main_apres))
        score += 6 * pioche * d + 4
    elif c == WITCH:
        score += 36 if nombre(ctx.stock, CURSE) > 0 else 8
        score += 4*(ctx.joueurs_actifs-2)
    elif c == HIRELING: score += 30 if ctx.tours_restants > 4 else 8
    elif c == carte('BANDIT'): score += 25
    elif c == carte('LIBRARY'): score += 6 * max(0, 7 - main_apres) * d - 2
    elif c == carte('SMITHY'): score += 18
    elif c == HARVEST: score += 6 * noms_differents(ctx, 4) * d - 2
    elif c == carte('MILITIA'): score += 17
    elif c == carte('FORTUNETELLER'): score += 16
    elif c == carte('COUNCILROOM'): score += 20
    if c == MONEYLENDER:
        if nombre(ctx.main, COPPER) == 0 or ctx.copies(COPPER) <= seuil_cuivre(ctx):
            return float('-inf')
        score += 14
    if c == CHAPEL:
        dechets = sum(nombre(ctx.main, x) for x in (ESTATE, CURSE)
                      if valeur_destruction(x, ctx) > 0)
        if ctx.copies(COPPER) > seuil_cuivre(ctx):
            dechets += nombre(ctx.main, COPPER)
        if dechets == 0: return float('-inf')
        score += min(35, 10 + 6 * dechets) if ctx.tours_restants > 6 else 0
    if c == REMAKE:
        # Obligatoire : 2 cartes écartées. Ne jouer que si c'est rentable.
        reste = Counter({k: nombre(ctx.main, k) for k in ctx.main})
        reste[c] -= 1
        valeurs = sorted((valeur_remake(k, ctx) for k, n in reste.items()
                          for _ in range(max(0, n))), reverse=True)[:2]
        if not valeurs or sum(valeurs) <= 0 or valeurs[-1] < -40:
            return float('-inf')
        score += min(40, sum(valeurs) / 4)
    if c == MINE and sum(nombre(ctx.main, x) for x in (COPPER, SILVER, GOLD)) == 0:
        return float('-inf')
    if c == REMODEL:
        candidates = [x for x in ctx.main if x != REMODEL and nombre(ctx.main, x) > 0]
        if not candidates or max(valeur_destruction(x, ctx) for x in candidates) < -5:
            return float('-inf')
    if c == carte('MAGNATE'):
        score += 5*sum(nombre(ctx.main, x) for x in TRESORS)
    if c == carte('ADVENTURER') and ctx.puissance_main_moyenne < 4.5: score += 10
    if c == carte('WORKSHOP') and ctx.tours_restants < 4: score -= 10
    if c == carte('CHANCELLOR') or c == carte('WOODCUTTER'): score -= 4
    if ctx.actions <= 1 and c in TERMINALES:
        score += 2
    return score


def valeur_destruction(c, ctx: Contexte) -> float:
    """Gain marginal à détruire c (positif = souhaitable), sans perdre l'économie."""
    perte = 10 * malus_nom_perdu(c, ctx)
    if perte:
        return _valeur_destruction_base(c, ctx) - perte
    return _valeur_destruction_base(c, ctx)


def _valeur_destruction_base(c, ctx: Contexte) -> float:
    if c == CURSE: return 100.0
    if c == ESTATE:
        return 64.0 if ctx.tours_restants > 6 else -40.0
    if c == COPPER:
        if ctx.copies(c) <= seuil_cuivre(ctx): return -100.0
        return 28.0 + 5*min(6, ctx.economies_ameliorees)
    if c in VICTOIRES: return -120.0
    if c == SILVER:
        return -85.0 if ctx.puissance_main_moyenne < 6 else -35.0
    if c == GOLD: return -150.0
    if c == PLATINUM: return -200.0
    if c == CURSEDGOLD:
        # Utile pour atteindre un palier, mais chaque usage donne une Malédiction.
        return 20.0 if ctx.economies_ameliorees >= 3 or ctx.tours_restants > 15 else -30.0
    if c in ACTIONS_CONNUES:
        return 8.0 if c in TERMINALES and ctx.copies(c) > 2 else -40.0
    return -30.0


def valeur_conservation(c, ctx: Contexte) -> float:
    """Valeur de conserver une carte en main face à une défausse forcée."""
    if c in VICTOIRES or c == CURSE: return -100.0
    if c in TRESORS: return 13.0 + 17*argent(c)
    if c in ACTIONS_CONNUES:
        if ctx.actions <= 0: return -15.0
        if ctx.actions == 1 and ctx.terminales > 1 and c in TERMINALES:
            return 30 + valeur_action(c, ctx)/5
        return 40 + max(0, valeur_action(c, ctx))/6
    return 0.0


def valeur_gain(c, ctx: Contexte, destination='discard') -> float:
    """Valeur d'une carte reçue gratuitement (Renouvellement, Maître artisan...)."""
    if c == CURSE:
        return -100.0
    stock = dict(ctx.stock)
    stock[c] = max(1, nombre(stock, c))
    local = replace(ctx, stock=stock, budget=max(ctx.budget, cout(c)),
                    score_relatif_connu=None)
    score = valeur_achat(c, local)
    if score == float('-inf'):
        score = -60.0
    if destination == 'deck':
        # Sur la pioche : la carte arrive dès la prochaine main (pas de délai).
        if c in VICTOIRES:
            score -= 20
        elif c in TRESORS or c in ACTIONS_CONNUES:
            score += 8
    return score


# ---------------------------------------------------------------------------
# Maître artisan : quelles cartes défausser ?
# ---------------------------------------------------------------------------
def _meilleur_achat(ctx: Contexte, budget: int) -> float:
    local = replace(ctx, budget=max(0, budget))
    valeurs = [valeur_achat(x, local) for x in CARTES_STRATEGIE
               if nombre(ctx.stock, x) > 0 and cout(x) <= budget]
    return max([0.0] + [v for v in valeurs if v != float('-inf')])


def plan_artificer(main: list, ctx: Contexte, bonus_money: int = 0):
    """Choisit les cartes à défausser pour Maître artisan.

    Défausser k cartes => recevoir sur la pioche une carte coûtant EXACTEMENT k.
    On compare, pour chaque k, la carte reçue et la perte de monnaie du tour.
    Retourne (Counter des cartes à défausser, carte visée ou None).
    """
    def cle(c):
        if c in MORTES:
            return (0, 0)
        if c in TRESORS:
            return (1, argent(c))
        return (2, 0)
    ordre = sorted(main, key=cle)
    candidats = [c for c in ordre if c not in ACTIONS_CONNUES]
    if ctx.actions <= 0:  # actions injouables : défaussables aussi
        candidats += [c for c in ordre if c in ACTIONS_CONNUES]
    budget_total = sum(argent(c) for c in main if c in TRESORS) + bonus_money
    reference = _meilleur_achat(ctx, budget_total)
    meilleur = (float('-inf'), 0, None)
    for k in range(0, len(candidats) + 1):
        perte = sum(argent(c) for c in candidats[:k] if c in TRESORS)
        cibles = [x for x in unique(*CARTES_STRATEGIE, CURSE)
                  if nombre(ctx.stock, x) > 0 and cout(x) == k]
        if cibles:
            cible = max(cibles, key=lambda x: valeur_gain(x, ctx, 'deck'))
            gain = valeur_gain(cible, ctx, 'deck')
        else:
            cible, gain = None, 0.0
        apres = _meilleur_achat(ctx, budget_total - perte) if perte else reference
        total = gain + apres - reference - 0.01 * k
        if total > meilleur[0]:
            meilleur = (total, k, cible)
    _, k, cible = meilleur
    return Counter(candidats[:k]), cible
