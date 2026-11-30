"""Tests : relevés et rapprochement (Chromium via Playwright). Aucune donnée réelle : libellés et montants inventés.
Lancer depuis la racine du dépôt :  PYTHONDONTWRITEBYTECODE=1 python3 tests/test_releves.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402

import test_sync as T  # noqa: E402
from test_sync import FauxSupabase, check, device  # noqa: E402

OPS = ('﻿Date;Libellé;Tiers;Montant;Relevé\r\n'
       '05/03/2026;PRLV TEST A;A;-40,00;n° 1 du 31/03/2026\r\n'
       '10/03/2026;VIR SEPA PAIE;PAIE;100,00;n° 1 du 31/03/2026\r\n'
       '02/04/2026;PRLV TEST B;B;-10,00;n° 2 du 30/04/2026\r\n')
RELS = ('﻿Relevé;Compte;Du;Au;Solde précédent;Nouveau solde\r\n'
        'n° 1 du 31/03/2026;CCP;01/03/2026;31/03/2026;500,00;560,00\r\n'
        'n° 2 du 30/04/2026;CCP;01/04/2026;30/04/2026;560,00;540,00\r\n')


def importe(pg, texte):
    pg.evaluate("() => { view = 'imp'; render(); }")
    pg.evaluate("(t) => onFile(t)", texte)


def test_releves(browser):
    print('Relevés et rapprochement')
    pg = device(browser, FauxSupabase())
    check('version 76', pg.evaluate("() => APP_VERSION") == '76')
    check('S.stmts existe', pg.evaluate("() => Array.isArray(S.stmts)"))
    pg.evaluate("() => { S.tx.push({id:'old',date:'2026-01-01',label:'ANCIEN',amount:-1,cat:'Divers',sub:'Non classé',payee:'',acc:S.accounts[0].id}); save(); }")
    # import des opérations avec la colonne Relevé
    importe(pg, OPS)
    check('colonne Relevé reconnue', pg.evaluate("() => imp.map.st") == 4)
    pg.once('dialog', lambda d: d.accept())
    pg.click('[data-a=doimport]')
    st = pg.evaluate("() => S.stmts.map(s => [s.num, s.end, s.open, s.close])")
    check('2 relevés créés (soldes inconnus)', st == [['1', '2026-03-31', None, None], ['2', '2026-04-30', None, None]], st)
    n = pg.evaluate("() => S.tx.filter(t => t.st).length")
    check('3 lignes rattachées, l’ancienne non', n == 3 and pg.evaluate("() => !S.tx.find(t => t.id === 'old').st"), n)
    # réimport : doublons, pas de nouveau relevé
    importe(pg, OPS)
    pg.once('dialog', lambda d: d.accept())
    pg.click('[data-a=doimport]')
    check('réimport : rien de dupliqué', pg.evaluate("() => [S.stmts.length, S.tx.length]") == [2, 4])
    # fichier relevés : soldes complétés
    importe(pg, RELS)
    check('fichier relevés détecté', pg.evaluate("() => imp.kind") == 'stm')
    pg.once('dialog', lambda d: d.accept())
    pg.click('[data-a=doimpstm]')
    st = pg.evaluate("() => S.stmts.map(s => [s.num, s.start, s.open, s.close])")
    check('soldes complétés, relevés non dupliqués', st == [['1', '2026-03-01', 500, 560], ['2', '2026-04-01', 560, 540]], st)
    c = pg.evaluate("() => stCalc(S.stmts[0])")
    check('relevé 1 : 500 − 40 + 100 = 560, écart nul', c['calc'] == 560 and c['ok'], c)
    c = pg.evaluate("() => stCalc(S.stmts[1])")
    check('relevé 2 : 560 − 10 = 550 ≠ 540, écart −10', c['calc'] == 550 and not c['ok'] and c['diff'] == -10, c)
    check('vue Relevés affiche l’écart', 'écart' in pg.inner_text('#app'))
    # saisie manuelle + rattachement par sélection
    pg.evaluate("() => { stAcc = S.stmts[0].acc; view = 'stm'; render(); }")
    pg.click('[data-a=newstm]')
    check('numéro proposé = suivant', pg.input_value('#st_num') == '3')
    check('solde de début = solde de fin du précédent', pg.input_value('#st_open') == '540')
    pg.fill('#st_end', '2026-05-31'); pg.fill('#st_close', '540')
    pg.click('[data-a=savestm]')
    check('relevé manuel créé', pg.evaluate("() => S.stmts.length") == 3)
    pg.evaluate("() => { view = 'tx'; sel = new Set(['old']); render(); }")
    pg.click('[data-a=selstm]')
    pg.select_option('#st_pick', index=1)
    pg.click('[data-a=applystm]')
    check('ligne rattachée par sélection', pg.evaluate("() => !!S.tx.find(t => t.id === 'old').st"))
    # suppression d’un relevé : lignes gardées, détachées
    pg.evaluate("() => { txCtx = {stId: S.stmts[0].id}; }")
    pg.once('dialog', lambda d: d.accept())
    pg.evaluate("() => delStm()")
    check('suppression : relevé retiré, lignes gardées et détachées', pg.evaluate("() => [S.stmts.length, S.tx.length, S.tx.filter(t => t.st && !stById(t.st)).length]") == [2, 4, 0])
    check('aucune erreur JavaScript', not pg.errors, pg.errors)


def test_toutes_ecritures_et_tri(browser):
    print('Toutes les écritures et tri')
    pg = device(browser, FauxSupabase())
    pg.evaluate("""() => { const a = S.accounts[0].id; const m = today().slice(0, 7);
      [['t1', '2024-01-10', 'ZEBRE', -30], ['t2', '2025-06-05', 'ABEILLE', -5], ['t3', m + '-02', 'MANGUE', 100]].forEach(([id, date, label, amount]) => S.tx.push({id, date, label, amount, cat: 'Divers', sub: 'Non classé', payee: '', acc: a}));
      save(); view = 'tx'; render(); }""")
    ids = lambda: pg.evaluate("() => filteredTx().items.map(t => t.id)")
    check('période seule : une ligne', ids() == ['t3'], ids())
    pg.click('[data-a=alltx]')
    check('toutes les écritures : 3 lignes, récentes d’abord', ids() == ['t3', 't2', 't1'], ids())
    check('barre de période masquée', pg.locator('.mnav').count() == 0)
    check('année affichée sur chaque ligne', 'row' in pg.inner_html('#list') and '2024' in pg.inner_text('#list'))
    pg.click('[data-a=sortdir]')
    check('date croissante', ids() == ['t1', 't2', 't3'], ids())
    pg.select_option('#sortk', 'label')
    check('tri par libellé croissant', ids() == ['t2', 't3', 't1'], ids())
    pg.select_option('#sortk', 'amount')
    check('tri par montant décroissant', ids() == ['t3', 't2', 't1'], ids())
    pg.click('[data-a=selstart]')
    pg.click('[data-a=selall]')
    check('sélection multiple sur toutes les écritures', pg.evaluate("() => sel.size") == 3)
    pg.click('[data-a=alltx]')
    check('retour à la période : sélection réduite', pg.evaluate("() => sel.size") == 1)
    check('aucune erreur JavaScript', not pg.errors, pg.errors)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        test_releves(browser)
        test_toutes_ecritures_et_tri(browser)
        browser.close()
    failed = [n for n, ok in T.RESULTS if not ok]
    print('\n%d vérifications, %d échec(s)' % (len(T.RESULTS), len(failed)))
    for n in failed:
        print('  ECHEC : ' + n)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
