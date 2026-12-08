"""API Dopynion Toulousain V8 : règles réunion 19 (Colonie, piles x5, 4 nouvelles cartes).

Le moteur n'expose pas forcément le deck intégral ; les comptes sont estimés.
Définir TOULOUSAIN_STATE_DB pour placer la base sur un disque persistant Alwaysdata.
"""
import json
import logging
import os
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from dopynion.data_model import (
    CardName, CardNameAndHand, Game, Hand, MoneyCardsInHand, PossibleCards,
)

from action import choisir_action
from achat import achat, cout_carte, monnaie_en_main, ors_maudits_utilises, priorites_achat
from reaction import (
    confirmer_defausse, choisir_defausse, confirmer_destruction,
    choisir_destruction, choisir_carte_recue,
    sauter_reception_en_main, choisir_monnaie_a_detruire,
    preparer_plan_artificer,
)
from strategie import Contexte, carte, nombre, quantites

logger = logging.getLogger('toulousain')
logging.basicConfig(level=logging.INFO)
app = FastAPI(title='Toulousain test - Dopynion V9')
DATABASE = Path(os.environ.get('TOULOUSAIN_STATE_DB',
    str(Path(__file__).with_name('toulousain_etat.sqlite3'))))
DECISIONS_LOG = os.environ.get('TOULOUSAIN_DECISIONS_LOG')
# Journal des parties (V8.1) : protège la route /journal si la variable est définie.
JOURNAL_TOKEN = os.environ.get('TOULOUSAIN_JOURNAL_TOKEN')
VERSION_BOT = 'V9.3'
# Mode soutien (V9.3) : si un joueur dont le nom contient ce texte est dans la
# partie (et que ce n'est pas nous), le bot le laisse gagner. Vide = désactivé.
ALLIE = os.environ.get('TOULOUSAIN_ALLIE', 'befre.alwaysdata.net').strip()


class DopynionResponseBool(BaseModel):
    game_id: str
    decision: bool


class DopynionResponseCardName(BaseModel):
    game_id: str
    decision: CardName


class DopynionResponseStr(BaseModel):
    game_id: str
    decision: str


def get_game_id(x_game_id: str = Header(description='ID of the game')) -> str:
    return x_game_id


GameIdDependency = Annotated[str, Depends(get_game_id)]


def _new_state():
    return {
        'turn': 0, 'actions': 1, 'buys': 1, 'bonus_money': 0,
        'money_remaining': None, 'purchased': {}, 'gained': {},
        'trashed': {}, 'observed': {}, 'piles': {}, 'joueurs_actifs': 2,
        'events': [], 'hirelings_jouees': 0,
        'pending_moneylender': False, 'moneylender_paid': False,
        'pending_confirmed_trash': None, 'provinces_initiales': None,
        # V8 : stock initial (piles vides + vitesse de vidage), écart de score,
        # carte Action en cours de résolution et plan du Maître artisan.
        'stock_initial': {}, 'ecart_score': None,
        'resolution': None, 'plan_artificer': None,
        # Journal : une entrée par tour, enregistrée en base à /end_game.
        'journal': [], 'debut': datetime.now(timezone.utc).isoformat(),
        'royaume': None, 'joueurs': None,
    }


def _log_decision(game_id: str, event: dict):
    if not DECISIONS_LOG:
        return
    try:
        path = Path(DECISIONS_LOG)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as f:
            f.write(json.dumps({'time':datetime.now(timezone.utc).isoformat(),
                    'game_id':game_id, **event}, ensure_ascii=False) + '\n')
    except OSError:
        logger.warning('Impossible d\'écrire les statistiques',exc_info=True)


def _entree_tour(s):
    """Entrée du journal pour le tour en cours (créée au premier /play du tour)."""
    journal = s.setdefault('journal', [])
    tour = int(s.get('turn', 0))
    if not journal or journal[-1].get('t') != tour:
        journal.append({'t': tour, 'a': [], 'b': []})
    return journal[-1]


def _journaliser_play(s, game, player, main, ctx, decision):
    """Note la main, l'horizon estimé, les scores et la décision prise."""
    try:
        e = _entree_tour(s)
        if 'main' not in e:
            e['main'] = {_nom(k): int(v) for k, v in quantites(main).items() if int(v)}
            e['horizon'] = round(float(ctx.tours_restants), 1)
            e['vides'] = int(ctx.piles_vides)
            e['scores'] = {str(p.name): int(p.score) for p in game.players}
            e['moi'] = int(player.score)
            e['deck'] = int(ctx.taille)
            e['stock'] = {_nom(k): int(v) for k, v in quantites(game.stock).items()}
        if s.get('royaume') is None:
            s['royaume'] = sorted(_nom(k) for k in quantites(game.stock))
            s['joueurs'] = [str(p.name) for p in game.players]
        verbe, _, nom = decision.partition(' ')
        if verbe == 'ACTION':
            e['a'].append(nom)
        elif verbe == 'BUY':
            e['b'].append(nom)
            e.setdefault('argent', int(s.get('money_remaining') or 0) + cout_carte(CardName(nom)))
        elif 'argent' not in e:
            e['argent'] = int(s.get('money_remaining') or 0)
    except Exception:  # le journal ne doit jamais bloquer une décision
        logger.warning('Journal : entrée ignorée', exc_info=True)


def _resume_partie(game_id, s):
    """Résumé enregistré à /end_game (None si la partie n'a pas été jouée)."""
    journal = s.get('journal') or []
    if not journal:
        return None
    dernier = next((e for e in reversed(journal) if 'scores' in e), {})
    return {
        'id': game_id, 'version': VERSION_BOT,
        'debut': s.get('debut'), 'fin': datetime.now(timezone.utc).isoformat(),
        'joueurs': s.get('joueurs'), 'nb_joueurs': len(s.get('joueurs') or []) or None,
        'royaume': s.get('royaume'), 'tours': int(s.get('turn', 0)),
        # Scores connus au début de notre DERNIER tour (pas forcément finaux).
        'derniers_scores': dernier.get('scores'),
        'achats': s.get('purchased'), 'gains': s.get('gained'),
        'detruits': s.get('trashed'), 'journal': journal,
        'evenements': s.get('events'),
    }


def _transition(game_id, func, *, fresh=False, remove=False):
    """Transaction par partie, persistante et sérialisée même entre workers.

    SQLite garantit que chaque lecture/modification/écriture est atomique.
    Conserver le fichier sur un disque local (pas un répertoire temporaire).
    """
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE, timeout=5, isolation_level=None)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS parties (id TEXT PRIMARY KEY, etat TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS journal_parties (id TEXT PRIMARY KEY, '
                   'fin TEXT NOT NULL, donnees TEXT NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT etat FROM parties WHERE id=?', (game_id,)).fetchone()
        state = _new_state() if fresh or row is None else json.loads(row[0])
        result = func(state)
        if remove:
            resume = _resume_partie(game_id, state)
            if resume is not None:
                db.execute('INSERT OR REPLACE INTO journal_parties(id,fin,donnees) VALUES(?,?,?)',
                           (game_id, resume['fin'], json.dumps(resume, ensure_ascii=False)))
            db.execute('DELETE FROM parties WHERE id=?', (game_id,))
        else:
            db.execute('INSERT INTO parties(id,etat) VALUES(?,?) '
                       'ON CONFLICT(id) DO UPDATE SET etat=excluded.etat',
                       (game_id,json.dumps(state,ensure_ascii=False)))
        db.commit()
    return result


def _nom(c) -> str:
    return getattr(c,'name',str(c).upper())


def _decodage(mapping) -> dict:
    resultat = {}
    for k, value in (mapping or {}).items():
        c = getattr(CardName,str(k), None)
        if c is not None:
            resultat[c]=max(0,int(value))
    return resultat


def _compter(state, champ, c, incr=1):
    if c is None: return
    mapping = state.setdefault(champ,{})
    k = _nom(c)
    mapping[k] = max(0,int(mapping.get(k,0))+incr)


def _contexte(state, *, main=None, stock=None, player_count=None) -> Contexte:
    supply = quantites(stock) if stock is not None else _decodage(state.get('piles'))
    hand = quantites(main) if main is not None else {}
    initial = _decodage(state.get('stock_initial'))
    # Le moteur RETIRE les piles vides du stock envoyé : une pile vide est une
    # pile vue au départ et absente (ou à 0) maintenant.
    if initial:
        vides = sum(1 for c in initial if nombre(supply, c) == 0)
    else:
        vides = sum(1 for v in supply.values() if int(v) == 0)
    ecart = state.get('ecart_score')
    hist = state.get('hist_piles') or []
    ancien = hist[0] if hist else None
    return Contexte(
        stock_ancien=_decodage(ancien['stock']) if ancien else {},
        tours_depuis_ancien=(int(state.get('turn', 0)) - int(ancien['t'])) if ancien else 0,
        stock_initial=initial,
        score_relatif_connu=None if ecart is None else float(ecart),
        ecart_allie=None if state.get('ecart_allie') is None else float(state['ecart_allie']),
        avance_allie=None if state.get('avance_allie') is None else float(state['avance_allie']),
        tour=max(1,int(state.get('turn',1))),
        stock=supply,
        main=hand,
        achats=_decodage(state.get('purchased')),
        gains=_decodage(state.get('gained')),
        detruits=_decodage(state.get('trashed')),
        observation=_decodage(state.get('observed')),
        provinces=nombre(supply,carte('PROVINCE')) if supply else 8,
        provinces_adverses_estimees=max(0,
            int(state.get('provinces_initiales') or 0)
            - nombre(supply, carte('PROVINCE'))
            - int(state.get('purchased',{}).get('PROVINCE',0))),
        piles_vides=vides,
        joueurs_actifs=int(player_count or state.get('joueurs_actifs',2)),
        actions=int(state.get('actions',1)),
        achats_restants=int(state.get('buys',1)),
        hirelings_jouees=int(state.get('hirelings_jouees',0)),
        budget=int(state.get('money_remaining') if state.get('money_remaining') is not None
                   else (monnaie_en_main(main) if main is not None else 0)
                       +int(state.get('bonus_money',0))),
    )


def _mesurer_stock(state,stock):
    if state.get('provinces_initiales') is None:
        compte = nombre(quantites(stock), carte('PROVINCE'))
        if compte > 0:
            state['provinces_initiales'] = compte
    actuel = {_nom(k): int(v) for k, v in quantites(stock).items()}
    initial = state.setdefault('stock_initial', {}) or {}
    for k, v in actuel.items():
        if v > int(initial.get(k, 0)):
            initial[k] = v
    state['stock_initial'] = initial
    state['piles'] = actuel
    # Un instantané par tour, 8 tours gardés : vitesse récente de vidage.
    hist = state.setdefault('hist_piles', [])
    tour = int(state.get('turn', 0))
    if not hist or hist[-1]['t'] != tour:
        hist.append({'t': tour, 'stock': actuel})
        state['hist_piles'] = hist[-9:]


def _mesurer_main(state,main):
    # Les malédictions reçues ne sont pas toutes signalées par un callback.
    # On ne peut en retenir qu'une borne basse du maximum vu simultanément.
    q=quantites(main)
    for c in (carte('CURSE'),):
        if c is not None:
            k=_nom(c)
            state['observed'][k]=max(int(state['observed'].get(k,0)),nombre(q,c))


def _player(game):
    players=list(getattr(game,'players',None) or [])
    # La V4 prenait le premier joueur ayant une main non nulle, ce qui peut
    # désigner un adversaire si plusieurs mains sont présentes dans le modèle.
    for p in players:
        # Nom réel côté arbitre : « [https://alves.alwaysdata.net/] Toulousain test (id) ».
        if 'Toulousain test' in str(getattr(p,'name','')) and getattr(p,'hand',None) is not None:
            return p
    hands=[p for p in players if getattr(p,'hand',None) is not None]
    return hands[0] if len(hands)==1 else None


def _ecart_score(game, player):
    """Notre score moins le meilleur score adverse (scores publics)."""
    try:
        autres = [int(p.score) for p in game.players if p is not player
                  and not getattr(p, 'eliminated', False)]
        if not autres:
            return None
        return int(player.score) - max(autres)
    except (AttributeError, TypeError, ValueError):
        return None


def _ecarts_allie(game, player):
    """(notre score - score allié, score allié - meilleur autre) ou (None, None)."""
    try:
        if not ALLIE or ALLIE in str(player.name):
            return None, None
        allies = [p for p in game.players if p is not player and ALLIE in str(p.name)]
        if not allies:
            return None, None
        allie = int(allies[0].score)
        autres = [int(p.score) for p in game.players if p is not player
                  and p is not allies[0] and not getattr(p, 'eliminated', False)]
        avance = allie - max(autres) if autres else float(allie)
        return int(player.score) - allie, avance
    except (AttributeError, TypeError, ValueError):
        return None, None


def _joueurs(game):
    players=list(getattr(game,'players',None) or [])
    return max(2,sum(1 for p in players if not any(
        getattr(p,x,None) is True for x in ('eliminated','is_eliminated','out'))))


def _carte_decision(decision):
    try:
        return CardName(decision.split()[-1])
    except (ValueError, IndexError, AttributeError):
        return None


def _extraire_carte(payload):
    for key in ('card_name','card','card_to_discard','card_to_trash'):
        val=getattr(payload,key,None)
        if isinstance(val,CardName): return val
        if val is not None:
            try: return CardName(getattr(val,'value',val))
            except (ValueError,TypeError): pass
    return None


def _confirmer_monnaie_preteur(state, card):
    """Crédite +3 SEULEMENT si un Cuivre est détruit après Prêteur sur gages."""
    if card == carte('COPPER') and state.get('pending_moneylender') and not state.get('moneylender_paid'):
        state['bonus_money'] = int(state.get('bonus_money', 0)) + 3
        if state.get('money_remaining') is not None:
            state['money_remaining'] = int(state['money_remaining']) + 3
        state['moneylender_paid'] = True
        state['pending_moneylender'] = False
        return True
    return False


def _compter_destruction(state, card, *, confirme=False):
    """Ne compte pas deux fois le même trash si deux hooks se suivent."""
    cle = _nom(card) if card is not None else None
    if not cle:
        return
    if not confirme and state.get('pending_confirmed_trash') == cle:
        state['pending_confirmed_trash'] = None
        return
    _compter(state, 'trashed', card)
    if confirme:
        state['pending_confirmed_trash'] = cle
    _evenement(state, 'TRASH', card)


def _evenement(state,category,card=None):
    event={'tour':state.get('turn',0),'type':category}
    if card is not None: event['carte']=_nom(card)
    state.setdefault('events',[]).append(event)
    state['events']=state['events'][-400:]
    return event


@app.exception_handler(Exception)
def unknown_exception_handler(_request:Request,exc:Exception):
    logger.exception('Erreur du bot')
    return JSONResponse(status_code=500,content={'message':'Erreur de la strategie',
                              'detail':str(exc),'name':exc.__class__.__name__})


@app.get('/',response_class=HTMLResponse)
def root():
    return "<html><body><h1>Toulousain test - Dopynion V9.3</h1><a href='/docs'>API</a></body></html>"


@app.get('/journal')
def journal(token: str | None = None, depuis: str | None = None, limite: int = 500):
    """Télécharge le journal des parties terminées (JSON), les plus récentes d'abord.

    Si TOULOUSAIN_JOURNAL_TOKEN est défini, il faut passer ?token=... .
    `depuis` : date ISO (ex. 2026-12-07) pour ne prendre que les parties récentes.
    """
    if JOURNAL_TOKEN and token != JOURNAL_TOKEN:
        return JSONResponse(status_code=403, content={'message': 'token invalide'})
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE, timeout=5)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS journal_parties (id TEXT PRIMARY KEY, '
                   'fin TEXT NOT NULL, donnees TEXT NOT NULL)')
        rows = db.execute('SELECT donnees FROM journal_parties WHERE fin >= ? '
                          'ORDER BY fin DESC LIMIT ?',
                          (depuis or '', max(1, min(5000, int(limite))))).fetchall()
    return {'joueur': 'Toulousain test', 'version': VERSION_BOT,
            'parties': [json.loads(r[0]) for r in rows]}


@app.get('/name')
def name():
    return 'Toulousain test'


@app.get('/start_game')
def start_game(game_id:GameIdDependency)->DopynionResponseStr:
    _transition(game_id,lambda s: None,fresh=True)
    return DopynionResponseStr(game_id=game_id,decision='OK')


@app.get('/start_turn')
def start_turn(game_id:GameIdDependency)->DopynionResponseStr:
    def change(s):
        s['turn']=int(s.get('turn',0))+1
        s.update(actions=1,buys=1,bonus_money=0,money_remaining=None,
                 pending_moneylender=False,moneylender_paid=False,
                 pending_confirmed_trash=None,resolution=None,plan_artificer=None,
                 phase_achat=False)
    _transition(game_id,change)
    return DopynionResponseStr(game_id=game_id,decision='OK')


@app.post('/play')
def play(game:Game,game_id:GameIdDependency)->DopynionResponseStr:
    player=_player(game)
    if player is None:
        logger.warning('Impossible d\'identifier notre main pour la partie %s',game_id)
        return DopynionResponseStr(game_id=game_id,decision='END_TURN')
    main=player.hand
    stock=game.stock
    def change(s):
        s['joueurs_actifs']=_joueurs(game)
        s['ecart_score']=_ecart_score(game,player)
        s['ecart_allie'],s['avance_allie']=_ecarts_allie(game,player)
        s['resolution']=None
        s['plan_artificer']=None
        _mesurer_stock(s,stock)
        _mesurer_main(s,main)
        ctx=_contexte(s,main=main,stock=stock)
        # Après un premier achat, le moteur est en phase Achat : plus d'ACTION.
        selection=None if s.get('phase_achat') else choisir_action(main,ctx)
        if selection is not None and int(s['actions'])>0:
            s['actions']=max(0,int(s['actions'])-1+selection.actions)
            s['buys']+=selection.buys
            s['bonus_money']+=selection.bonus_money
            if carte('MONEYLENDER') is not None and selection.decision == f"ACTION {carte('MONEYLENDER').value}":
                s['pending_moneylender'] = True
                s['moneylender_paid'] = False
            hireling = carte('HIRELING')
            if hireling is not None and selection.decision == f'ACTION {hireling.value}':
                s['hirelings_jouees'] = int(s.get('hirelings_jouees',0)) + 1
            # Encore en phase Actions : le budget n'a normalement pas été figé.
            s['money_remaining']=None
            # Carte en cours : les hooks suivants (défausse / écart) en dépendent.
            s['resolution']=_nom(carte_jouee) if (carte_jouee:=_carte_decision(selection.decision)) else None
            event=_evenement(s,'ACTION',selection.decision.split()[-1])
            _log_decision(game_id,event)
            return selection.decision
        if s['money_remaining'] is None:
            s['money_remaining']=monnaie_en_main(main)+int(s['bonus_money'])
        ctx=_contexte(s,main=main,stock=stock)
        ranked=priorites_achat(stock,contexte=ctx,achats_restants=int(s['buys']))
        if int(s['buys'])>0:
            for target in ranked:
                budget=int(s['money_remaining'])
                cmd=achat(main,target,stock,
                    monnaie_disponible=budget-monnaie_en_main(main),
                    achats_restants=int(s['buys']))
                if cmd:
                    # Or maudit dépensé => une Malédiction reçue (pas de hook).
                    maudits=ors_maudits_utilises(quantites(main),budget,cout_carte(target))
                    if maudits and nombre(quantites(stock),carte('CURSE'))>0:
                        _compter(s,'gained',carte('CURSE'),maudits)
                        _evenement(s,'OR_MAUDIT',target)
                    s['money_remaining']=max(0,budget-cout_carte(target))
                    s['buys']-=1
                    s['phase_achat']=True
                    _compter(s,'purchased',target)
                    event=_evenement(s,'BUY',target)
                    _log_decision(game_id,event)
                    return cmd
        return 'END_TURN'
    def change_et_journal(s):
        decision=change(s)
        _journaliser_play(s,game,player,main,
            _contexte(s,main=main,stock=stock),decision)
        return decision
    decision=_transition(game_id,change_et_journal)
    return DopynionResponseStr(game_id=game_id,decision=decision)


@app.get('/end_game')
def end_game(game_id:GameIdDependency)->DopynionResponseStr:
    _transition(game_id,lambda s: None,remove=True)
    return DopynionResponseStr(game_id=game_id,decision='OK')


@app.post('/confirm_discard_card_from_hand')
def confirm_discard_card_from_hand(game_id:GameIdDependency,
    decision_input:CardNameAndHand)->DopynionResponseBool:
    card=_extraire_carte(decision_input)
    hand=list(getattr(decision_input,'hand',None) or [])
    def change(s):
        ctx=_contexte(s,main=_cards(hand))
        if s.get('resolution')=='ARTIFICER':
            # Maître artisan : le 1er appel reçoit la main complète -> plan.
            if s.get('plan_artificer') is None:
                plan,cible=preparer_plan_artificer(hand,contexte=ctx,
                    bonus_money=int(s.get('bonus_money',0)))
                s['plan_artificer']={'defausse':{_nom(k):v for k,v in plan.items()},
                                     'cible':_nom(cible) if cible else None}
                _evenement(s,'PLAN_ARTIFICER',cible)
            reste=s['plan_artificer']['defausse']
            k=_nom(card) if card is not None else None
            if k and int(reste.get(k,0))>0:
                reste[k]=int(reste[k])-1
                return True
            return False
        return confirmer_defausse(card,hand,contexte=ctx)
    return DopynionResponseBool(game_id=game_id,decision=_transition(game_id,change))


class _cards:
    def __init__(self,values):
        self.quantities=Counter(values)


@app.post('/discard_card_from_hand')
def discard_card_from_hand(game_id:GameIdDependency,
    decision_input:Hand)->DopynionResponseCardName:
    hand=list(decision_input.hand)
    def change(s):
        card=choisir_defausse(hand,contexte=_contexte(s,main=_cards(hand)))
        _evenement(s,'DISCARD',card)
        return card
    return DopynionResponseCardName(game_id=game_id,decision=_transition(game_id,change))


@app.post('/confirm_trash_card_from_hand')
def confirm_trash_card_from_hand(game_id:GameIdDependency,
    decision_input:CardNameAndHand)->DopynionResponseBool:
    card=_extraire_carte(decision_input)
    hand=list(getattr(decision_input,'hand',None) or [])
    def change(s):
        decision=confirmer_destruction(card,contexte=_contexte(s,main=_cards(hand)))
        if decision:
            _compter_destruction(s,card,confirme=True)
            _confirmer_monnaie_preteur(s,card)
        return decision
    return DopynionResponseBool(game_id=game_id,decision=_transition(game_id,change))


@app.post('/trash_card_from_hand')
def trash_card_from_hand(game_id:GameIdDependency,
    decision_input:Hand)->DopynionResponseCardName:
    hand=list(decision_input.hand)
    def change(s):
        card=choisir_destruction(hand,contexte=_contexte(s,main=_cards(hand)),
            renouvellement=s.get('resolution')=='REMAKE')
        if hand:
            _compter_destruction(s,card)
            _confirmer_monnaie_preteur(s,card)
        return card
    return DopynionResponseCardName(game_id=game_id,decision=_transition(game_id,change))


@app.post('/confirm_discard_deck')
def confirm_discard_deck(game_id:GameIdDependency)->DopynionResponseBool:
    # Sans connaître la composition actuelle de la pioche et de la défausse,
    # on ne peut pas estimer correctement le bénéfice du Chancellor.
    return DopynionResponseBool(game_id=game_id,decision=False)


@app.post('/choose_card_to_receive_in_discard')
def choose_card_to_receive_in_discard(game_id:GameIdDependency,
    decision_input:PossibleCards)->DopynionResponseCardName:
    return _receive(game_id,list(decision_input.possible_cards),'discard')


def _receive(game_id,possibles,destination):
    def change(s):
        ctx=_contexte(s)
        chosen=choisir_carte_recue(possibles,destination=destination,contexte=ctx)
        if possibles:
            _compter(s,'gained',chosen)
            _evenement(s,'GAIN_'+destination,chosen)
        return chosen
    return DopynionResponseCardName(game_id=game_id,decision=_transition(game_id,change))


@app.post('/choose_card_to_receive_in_deck')
def choose_card_to_receive_in_deck(game_id:GameIdDependency,
    decision_input:PossibleCards)->DopynionResponseCardName:
    return _receive(game_id,list(decision_input.possible_cards),'deck')


@app.post('/skip_card_reception_in_hand')
def skip_card_reception_in_hand(game_id:GameIdDependency,
    decision_input:CardNameAndHand)->DopynionResponseBool:
    card=_extraire_carte(decision_input)
    hand=list(getattr(decision_input,'hand',None) or [])
    decision=_transition(game_id,lambda s: sauter_reception_en_main(
        card,contexte=_contexte(s,main=_cards(hand))))
    return DopynionResponseBool(game_id=game_id,decision=decision)


@app.post('/trash_money_card_for_better_money_card')
def trash_money_card_for_better_money_card(game_id:GameIdDependency,
    decision_input:MoneyCardsInHand)->DopynionResponseCardName:
    monies=list(decision_input.money_in_hand)
    def change(s):
        chosen=choisir_monnaie_a_detruire(monies,contexte=_contexte(s))
        if monies:
            _compter(s,'trashed',chosen)
            _evenement(s,'TRASH',chosen)
        return chosen
    return DopynionResponseCardName(game_id=game_id,decision=_transition(game_id,change))
