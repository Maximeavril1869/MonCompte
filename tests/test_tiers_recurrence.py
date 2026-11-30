"""Tests : champ Tiers dans les récurrences (Chromium via Playwright).

Réutilise les outils de test_sync.py. Aucune donnée réelle : libellés et montants inventés.
Lancer depuis la racine du dépôt :  PYTHONDONTWRITEBYTECODE=1 python3 tests/test_tiers_recurrence.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402

import test_sync as T  # noqa: E402
from test_sync import FauxSupabase, check, device  # noqa: E402


def test_tiers(browser):
    print('Tiers dans les récurrences')
    pg = device(browser, FauxSupabase())
    pg.evaluate("() => openRec()")
    check('le formulaire propose un champ Tiers', pg.locator('#r_pay').count() == 1)
    pg.fill('#r_lab', 'Abonnement test')
    pg.fill('#r_pay', 'ma  salle test')
    pg.fill('#r_amt', '30')
    pg.click('[data-a=saverec]')
    r = pg.evaluate("() => S.rec[S.rec.length - 1]")
    check('le tiers est enregistré en majuscules', r.get('payee') == 'MA SALLE TEST', r)
    pg.evaluate("(id) => openRec(id)", r['id'])
    check('le tiers est réaffiché à la modification', pg.input_value('#r_pay') == 'MA SALLE TEST')
    pg.fill('#r_pay', '')
    pg.click('[data-a=saverec]')
    r2 = pg.evaluate("(id) => S.rec.find((x) => x.id === id)", r['id'])
    check('le tiers peut être vidé (facultatif)', not r2.get('payee'), r2)
    pg.evaluate("(id) => openRec(id)", r['id'])
    pg.fill('#r_pay', 'salle test')
    pg.click('[data-a=saverec]')
    pg.click('[data-a=nav][data-v=rec]')
    check('le tiers apparaît dans la liste des récurrences', 'SALLE TEST' in pg.inner_text('#app') if pg.locator('#app').count() else 'SALLE TEST' in pg.inner_text('body'))
    d = pg.evaluate("() => dueRange(today(), '2099-12-31')[0]")
    check('l’échéance proposée porte le tiers de la récurrence', d and d['r'].get('payee') == 'SALLE TEST', d)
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
