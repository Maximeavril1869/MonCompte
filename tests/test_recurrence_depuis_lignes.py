"""Tests : créer une récurrence à partir de lignes cochées (Chromium via Playwright).

Réutilise les outils de test_sync.py. Aucune donnée réelle : libellés et montants inventés.
Lancer depuis la racine du dépôt :  PYTHONDONTWRITEBYTECODE=1 python3 tests/test_recurrence_depuis_lignes.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402

import test_sync as T  # noqa: E402
from test_sync import FauxSupabase, check, device  # noqa: E402

LIGNES = [  # montants et jours différents, un mois manquant (avril)
    ('l1', '2026-01-03', 'PRLV SEPA ENERGIE TEST', -40.0),
    ('l2', '2026-02-05', 'PRLV SEPA ENERGIE TEST', -40.0),
    ('l3', '2026-03-04', 'PRLV SEPA ENERGIE TEST', -42.5),
    ('l4', '2026-05-12', 'PRLV SEPA ENERGIE TEST', -45.0),
]


def test_depuis_lignes(browser):
    print('Récurrence à partir de lignes cochées')
    pg = device(browser, FauxSupabase())
    pg.evaluate("""(L) => { const a = defAcc(); L.forEach(([id, date, label, amount]) => S.tx.push({id, date, label, amount, cat: 'Divers', sub: 'Non classé', payee: '', acc: a}));
      S.tx.push({id: 'x1', date: '2026-02-10', label: 'AUTRE', amount: -5, cat: 'Divers', sub: 'Non classé', payee: '', acc: a, recKey: 'zz|2026-02-10'}); save(); }""", LIGNES)
    pg.evaluate("() => { view = 'tx'; sel = new Set(['l1', 'l2', 'l3', 'l4', 'x1']); render(); }")
    check('le bouton Récurrence apparaît en mode sélection', pg.locator('[data-a=selrec]').count() == 1)
    pg.once('dialog', lambda d: d.accept())  # 1 ligne déjà rattachée laissée de côté
    pg.click('[data-a=selrec]')
    check('le formulaire reprend le montant de la plus récente', pg.input_value('#r_amt') == '45', pg.input_value('#r_amt'))
    check('fréquence déduite : mensuelle', pg.input_value('#r_freq') == 'monthly')
    check('jour repris de la plus récente', pg.input_value('#r_day') == '12')
    check('mot-clé CSV proposé', pg.input_value('#r_match') != '', pg.input_value('#r_match'))
    pg.fill('#r_lab', 'Énergie')
    msgs = []
    pg.once('dialog', lambda d: (msgs.append(d.message), d.accept()))
    pg.click('[data-a=saverec]')
    r = pg.evaluate("() => S.rec[S.rec.length - 1]")
    tx = pg.evaluate("() => S.tx.filter((t) => t.id[0] === 'l').map((t) => [t.id, t.date, t.amount, t.recKey])")
    check('les 4 lignes sont rattachées', all(t[3] and t[3].startswith(r['id'] + '|') for t in tx), tx)
    check('chaque ligne garde sa date et son montant', [(t[1], t[2]) for t in tx] == [(l[1], l[3]) for l in LIGNES], tx)
    check('les clés sont distinctes', len({t[3] for t in tx}) == 4, tx)
    check('historique de montant reconstitué', [e['amount'] for e in r.get('hist', [])] == [-40, -42.5, -45], r.get('hist'))
    amt = pg.evaluate("(id) => { const r = S.rec.find((x) => x.id === id); return [amountAt(r, '2026-02-12'), amountAt(r, '2026-03-12'), amountAt(r, '2026-12-12')]; }", r['id'])
    check('montant selon la date', amt == [-40, -42.5, -45], amt)
    check('avril (sans ligne) est ignoré', (r['id'] + '|2026-04-12') in pg.evaluate("() => S.skips"))
    due = pg.evaluate("(id) => dueItems('2026-04').concat(dueItems('2026-03')).filter((d) => d.r.id === id).length", r['id'])
    check('plus d’échéance à valider avant la dernière ligne', due == 0, due)
    check('message récapitulatif', msgs and '4 ligne(s) rattachée(s)' in msgs[0], msgs)
    check('la sélection est terminée', pg.evaluate("() => sel === null"))
    check('version 78 affichée', pg.evaluate("() => APP_VERSION") == '78')
    check('aucune erreur JavaScript', not pg.errors, pg.errors)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        test_depuis_lignes(browser)
        browser.close()
    failed = [n for n, ok in T.RESULTS if not ok]
    print('\n%d vérifications, %d échec(s)' % (len(T.RESULTS), len(failed)))
    for n in failed:
        print('  ECHEC : ' + n)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
