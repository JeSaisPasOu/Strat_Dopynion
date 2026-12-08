"""Analyse du journal des parties du bot (route /journal du serveur V8).

Usage :
    python outils/analyse_journal.py https://alves.alwaysdata.net/journal?token=XXX
    python outils/analyse_journal.py journal.json            # fichier déjà téléchargé
    python outils/analyse_journal.py journal.json -o rapport.md

Produit un rapport Markdown. « Gagnée » = en tête (ou à égalité) au début de
notre DERNIER tour : les adversaires jouent parfois encore après, c'est donc
une estimation. Les points sont des corrélations, pas des causes.
"""
import argparse
import json
import statistics as st
import sys
import urllib.request
from collections import Counter, defaultdict

NOM = 'Toulousain test'


def charger(source):
    if source.startswith('http'):
        with urllib.request.urlopen(source, timeout=60) as r:
            return json.load(r)
    with open(source, encoding='utf-8') as f:
        return json.load(f)


def moy(valeurs, n=1):
    valeurs = [v for v in valeurs if v is not None]
    return round(st.mean(valeurs), n) if valeurs else '-'


def premier_tour(partie, carte):
    for e in partie['journal']:
        if carte in e.get('b', []):
            return e['t']
    return None


def ecart_final(partie):
    scores = partie.get('derniers_scores') or {}
    moi = scores.get(NOM)
    autres = [v for k, v in scores.items() if k != NOM]
    if moi is None or not autres:
        return None
    return moi - max(autres)


def analyser(donnees):
    parties = [p for p in donnees.get('parties', []) if p.get('journal')]
    out = []
    w = out.append
    w(f"# Analyse du journal — {donnees.get('joueur', NOM)} ({donnees.get('version', '?')})\n")
    if not parties:
        w('Aucune partie terminée dans le journal.')
        return '\n'.join(out)
    debut = min(p['debut'] or '' for p in parties)
    fin = max(p['fin'] for p in parties)
    w(f'- Parties : **{len(parties)}** (du {debut[:16]} au {fin[:16]} UTC)')
    ecarts = [ecart_final(p) for p in parties]
    gagnees = [e is not None and e >= 0 for e in ecarts]
    w(f'- En tête au dernier tour : **{sum(gagnees)}/{len(parties)} '
      f'({100*sum(gagnees)/len(parties):.0f} %)** — estimation')
    w(f'- Tours moyens : **{moy([p["tours"] for p in parties])}**')
    w(f'- Écart moyen avec le meilleur adversaire : **{moy(ecarts)} PV**\n')

    w('## Par nombre de joueurs\n')
    w('| Joueurs | Parties | En tête | Tours moyens | Écart moyen |')
    w('|---:|---:|---:|---:|---:|')
    groupes = defaultdict(list)
    for p, g, e in zip(parties, gagnees, ecarts):
        groupes[p.get('nb_joueurs')].append((p, g, e))
    for n in sorted(groupes, key=lambda x: x or 0):
        lot = groupes[n]
        w(f'| {n} | {len(lot)} | {sum(g for _, g, _ in lot)} | '
          f'{moy([p["tours"] for p, _, _ in lot])} | {moy([e for _, _, e in lot])} |')

    w('\n## Rythme de l\'économie\n')
    w('| Repère | Gagnées | Perdues |')
    w('|---|---:|---:|')
    for carte in ('GOLD', 'PLATINUM', 'COLONY', 'PROVINCE'):
        g = [premier_tour(p, carte.lower()) for p, ok in zip(parties, gagnees) if ok]
        l = [premier_tour(p, carte.lower()) for p, ok in zip(parties, gagnees) if not ok]
        w(f'| 1er achat {carte.lower()} (tour moyen) | {moy(g)} | {moy(l)} |')
    for borne in (10, 20, 30):
        def argent_moyen(lot):
            return moy([e.get('argent') for p in lot for e in p['journal'] if e['t'] <= borne])
        w(f'| Argent moyen par tour (tours 1-{borne}) | '
          f'{argent_moyen([p for p, ok in zip(parties, gagnees) if ok])} | '
          f'{argent_moyen([p for p, ok in zip(parties, gagnees) if not ok])} |')
    sans = lambda lot: moy([sum(1 for e in p['journal'] if not e['b']) for p in lot])
    w(f'| Tours sans achat (par partie) | {sans([p for p, ok in zip(parties, gagnees) if ok])} | '
      f'{sans([p for p, ok in zip(parties, gagnees) if not ok])} |')

    w('\n## Estimation de la durée restante (horizon)\n')
    w('Écart entre l\'horizon estimé et les tours réellement restants (positif = '
      'le bot croyait la fin plus lointaine qu\'elle ne l\'était).\n')
    w('| Phase | Erreur moyenne | Erreur absolue moyenne |')
    w('|---|---:|---:|')
    phases = defaultdict(list)
    for p in parties:
        for e in p['journal']:
            if 'horizon' not in e:
                continue
            reel = p['tours'] - e['t'] + 1
            part = e['t'] / max(1, p['tours'])
            phase = 'début (1er tiers)' if part < 1/3 else 'milieu' if part < 2/3 else 'fin (dernier tiers)'
            phases[phase].append(e['horizon'] - reel)
    for phase in ('début (1er tiers)', 'milieu', 'fin (dernier tiers)'):
        v = phases.get(phase, [])
        w(f'| {phase} | {moy(v)} | {moy([abs(x) for x in v])} |')

    w('\n## Cartes achetées et résultat\n')
    w('Par partie, moyenne. Corrélation seulement.\n')
    w('| Carte | Achats / partie | Parties avec | En tête avec | En tête sans |')
    w('|---|---:|---:|---:|---:|')
    total = Counter()
    for p in parties:
        total.update(p.get('achats') or {})
    for carte, n in total.most_common():
        avec = [ok for p, ok in zip(parties, gagnees) if (p.get('achats') or {}).get(carte)]
        sans_ = [ok for p, ok in zip(parties, gagnees) if not (p.get('achats') or {}).get(carte)]
        pct = lambda l: f'{100*sum(l)/len(l):.0f} %' if l else '-'
        w(f'| {carte.lower()} | {n/len(parties):.2f} | {len(avec)} | {pct(avec)} | {pct(sans_)} |')

    w('\n## Cartes Action jouées\n')
    jouees = Counter(a for p in parties for e in p['journal'] for a in e.get('a', []))
    w('| Carte | Jeux / partie |')
    w('|---|---:|')
    for carte, n in jouees.most_common():
        w(f'| {carte} | {n/len(parties):.2f} |')

    w('\n## Nouvelles cartes (réunion 19)\n')
    ev = Counter((x.get('type'), x.get('carte')) for p in parties for x in p.get('evenements') or [])
    plans = Counter(c for (t, c), n in ev.items() for _ in range(n) if t == 'PLAN_ARTIFICER')
    w(f'- Maître artisan : {sum(plans.values())} plans ; cartes visées : '
      + (', '.join(f'{c or "aucune"} x{n}' for c, n in plans.most_common()) or '-'))
    recus = Counter(c for (t, c), n in ev.items() for _ in range(n) if t and t.startswith('GAIN_'))
    w('- Cartes reçues (Renouvellement, Maître artisan...) : '
      + (', '.join(f'{c} x{n}' for c, n in recus.most_common(12)) or '-'))
    detruits = Counter()
    for p in parties:
        detruits.update(p.get('detruits') or {})
    w('- Cartes écartées : ' + (', '.join(f'{c.lower()} x{n}' for c, n in detruits.most_common()) or '-'))

    w('\n## Royaumes\n')
    w('| Carte du royaume | Parties | En tête |')
    w('|---|---:|---:|')
    base = {'COPPER', 'SILVER', 'GOLD', 'PLATINUM', 'ESTATE', 'DUCHY', 'PROVINCE', 'COLONY', 'CURSE'}
    roy = defaultdict(list)
    for p, ok in zip(parties, gagnees):
        for c in p.get('royaume') or []:
            if c not in base:
                roy[c].append(ok)
    for c, l in sorted(roy.items(), key=lambda x: sum(x[1]) / len(x[1])):
        w(f'| {c.lower()} | {len(l)} | {100*sum(l)/len(l):.0f} % |')

    w('\n## Parties perdues (les 10 pires écarts)\n')
    pires = sorted(((e, p) for e, p in zip(ecarts, parties) if e is not None and e < 0),
                   key=lambda x: x[0])[:10]
    for e, p in pires:
        achats = Counter(p.get('achats') or {})
        w(f"- `{p['id']}` : écart {e} PV, {p['tours']} tours, {p.get('nb_joueurs')} joueurs ; "
          f"achats : {', '.join(f'{c.lower()} x{n}' for c, n in achats.most_common(8))}")
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source', help='URL de /journal ou fichier JSON')
    ap.add_argument('-o', '--sortie', help='fichier Markdown de sortie')
    ap.add_argument('--json', help='enregistrer aussi les données brutes ici')
    args = ap.parse_args()
    donnees = charger(args.source)
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump(donnees, f, ensure_ascii=False)
    rapport = analyser(donnees)
    if args.sortie:
        with open(args.sortie, 'w', encoding='utf-8') as f:
            f.write(rapport + '\n')
        print(f'Rapport écrit dans {args.sortie}')
    else:
        sys.stdout.write(rapport + '\n')


if __name__ == '__main__':
    main()
