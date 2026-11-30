"""Tests : menu Tiers de Réglages (liste, recherche, sélection, fusion, renommage). Données inventées.
Lancer depuis la racine du dépôt :  PYTHONDONTWRITEBYTECODE=1 python3 tests/test_tiers.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402

import test_sync as T  # noqa: E402
from test_sync import FauxSupabase, check, device  # noqa: E402


def test_tiers(browser):
    print('Menu Tiers : fusion')
    pg = device(browser, FauxSupabase())
    pg.evaluate("""() => { const a = S.accounts[0].id;
      [['t1', 'LECLERC', -10], ['t2', 'LECLERC', -20], ['t3', 'E.LECLERC', -5], ['t4', 'ALDI', -8], ['t5', '', -1]].forEach(([id, payee, amount]) =>
        S.tx.push({id, date: '2026-01-05', label: payee || 'X', amount, cat: 'Divers', sub: 'Non classé', payee, acc: a}));
      S.rec.push({id: 'r1', label: 'Courses', payee: 'E.LECLERC', freq: 'monthly', day: 5, start: '2026-01-05', amount: -30, cat: 'Divers', sub: 'Non classé', acc: a});
      S.rules.push({kw: 'leclerc', cat: 'Alimentation', sub: 'Courses', payee: 'E.LECLERC'});
      save(); view = 'set'; FOLD.tiers = true; render(); }""")
    check('3 tiers listés', pg.locator('[data-pay]').count() == 3, pg.locator('[data-pay]').count())
    check('bouton désactivé sans sélection', pg.locator('[data-a=paymerge]').is_disabled())
    pg.fill('#pay_q', 'lecl')
    check('recherche : 2 tiers', pg.locator('[data-pay]').count() == 2)
    check('le champ garde le texte tapé', pg.input_value('#pay_q') == 'lecl')
    pg.locator('[data-pay="LECLERC"]').check()
    pg.locator('[data-pay="E.LECLERC"]').check()
    check('sélection de 2 : bouton « Fusionner (2) »', 'Fusionner (2)' in pg.inner_text('[data-a=paymerge]'), pg.inner_text('[data-a=paymerge]'))
    pg.click('[data-a=paymerge]')
    check('nom proposé = le plus utilisé', pg.input_value('#pay_to') == 'LECLERC')
    pg.fill('#pay_to', 'leclerc drive')
    msgs = []
    pg.once('dialog', lambda d: (msgs.append(d.message), d.accept()))
    pg.click('[data-a=dopaymerge]')
    r = pg.evaluate("() => [S.tx.filter(t => t.payee === 'LECLERC DRIVE').length, S.rec[0].payee, S.rules[0].payee, S.tx.filter(t => t.payee === 'ALDI').length, S.tx.filter(t => !t.payee).length, S.tx.length]")
    check('lignes, récurrence et règle fusionnées, le reste intact', r == [3, 'LECLERC DRIVE', 'LECLERC DRIVE', 1, 1, 5], r)
    check('message avec le nombre', msgs and msgs[0].startswith('5 élément'), msgs)
    pg.evaluate("() => { FOLD.tiers = true; render(); }")
    check('liste filtrée à jour : 1 tiers', pg.locator('[data-pay]').count() == 1)
    pg.fill('#pay_q', '')
    check('liste à jour : 2 tiers', pg.locator('[data-pay]').count() == 2)
    # renommer un seul
    pg.click('[data-a=payclear]')
    pg.locator('[data-pay="ALDI"]').check()
    check('une seule case : « Renommer »', 'Renommer' in pg.inner_text('[data-a=paymerge]'))
    pg.click('[data-a=paymerge]'); pg.fill('#pay_to', 'Aldi Market')
    pg.once('dialog', lambda d: d.accept()); pg.click('[data-a=dopaymerge]')
    check('renommage', pg.evaluate("() => S.tx.find(t => t.id === 't4').payee") == 'ALDI MARKET')
    check('version 78', pg.evaluate("() => APP_VERSION") == '78')
    check('aucune erreur JavaScript', not pg.errors, pg.errors)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        test_tiers(browser)
        browser.close()
    failed = [n for n, ok in T.RESULTS if not ok]
    print('\n%d vérifications, %d échec(s)' % (len(T.RESULTS), len(failed)))
    for n in failed:
        print('  ECHEC : ' + n)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
