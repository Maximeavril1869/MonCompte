"""Tests : tri manuel des comptes et des catégories par flèches (Réglages), Chromium via Playwright.

Réutilise les outils de test_sync.py. Aucune donnée réelle : noms de comptes inventés.
Lancer depuis la racine du dépôt :  PYTHONDONTWRITEBYTECODE=1 python3 tests/test_tri_manuel.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402

import test_sync as T  # noqa: E402
from test_sync import FauxSupabase, check, device  # noqa: E402


def etat(pg):
    s = {
        'v': 2,
        'accounts': [
            {'id': 'a1', 'name': 'Compte A', 'type': 'courant', 'opening': 0, 'cash': True, 'group': 'Banque Alpha'},
            {'id': 'a2', 'name': 'Livret B', 'type': 'livret', 'opening': 0, 'cash': False, 'group': 'Banque Alpha'},
            {'id': 'a3', 'name': 'Compte C', 'type': 'courant', 'opening': 0, 'cash': True, 'group': 'Banque Beta'},
            {'id': 'a4', 'name': 'Compte D', 'type': 'courant', 'opening': 0, 'cash': True, 'group': 'Banque Alpha'},
        ],
        'shown': ['a1', 'a2', 'a3', 'a4'], 'tx': [], 'rec': [], 'plans': [], 'rules': [], 'budgets': {}, 'csvMaps': {}, 'skips': [],
    }
    pg.evaluate("([k, v]) => localStorage.setItem(k, JSON.stringify(v))", [T.KEY, s])
    pg.reload()


def ouvre(pg, fold):
    pg.click('[data-a=nav][data-v=set]')
    pg.evaluate("(k) => { const d = document.querySelector('details[data-fold=\"' + k + '\"]'); if (d) d.open = true; }", fold)


def noms(pg):
    return pg.evaluate("() => S.accounts.map((a) => a.name)")


def test_comptes(browser):
    print('Tri manuel des comptes')
    pg = device(browser, FauxSupabase())
    etat(pg)
    ouvre(pg, 'comptes')
    pg.evaluate("() => document.querySelectorAll('details.grp').forEach((d) => (d.open = true))")
    check('ordre de départ', noms(pg) == ['Compte A', 'Livret B', 'Compte C', 'Compte D'], noms(pg))
    check('premier du groupe : flèche haut désactivée', pg.is_disabled('[data-a=accup][data-id=a1]'))
    check('dernier du groupe : flèche bas désactivée', pg.is_disabled('[data-a=accdown][data-id=a4]'))
    check('compte seul dans son groupe : aucune flèche', pg.locator('[data-a=accup][data-id=a3]').count() == 0)
    pg.click('[data-a=accdown][data-id=a2]')
    check('descendre Livret B l’échange avec Compte D (même banque), Compte C d’une autre banque ne bouge pas', noms(pg) == ['Compte A', 'Compte D', 'Compte C', 'Livret B'], noms(pg))
    pg.evaluate("() => document.querySelectorAll('details.grp').forEach((d) => (d.open = true))")
    pg.click('[data-a=accup][data-id=a4]')
    check('monter Compte D le place avant Compte A', noms(pg) == ['Compte D', 'Compte A', 'Compte C', 'Livret B'], noms(pg))
    check('l’édition d’un compte reste accessible (la ligne n’est pas cassée)', pg.locator('[data-a=editacc][data-id=a1]').count() == 1)
    check('toucher une flèche n’ouvre pas la fiche du compte', not pg.is_visible('#ac_name'))
    pg.reload()
    check('l’ordre survit à un rechargement', noms(pg) == ['Compte D', 'Compte A', 'Compte C', 'Livret B'], noms(pg))
    check('aucune erreur JavaScript', not pg.errors, pg.errors)


def test_categories(browser):
    print('Tri manuel des catégories')
    pg = device(browser, FauxSupabase())
    etat(pg)
    ouvre(pg, 'categories')
    base = pg.evaluate("() => catKeys()")
    check('ordre d’origine par défaut', base[:3] == ['Revenus', 'Logement', 'Voiture'], base)
    check('première catégorie : flèche haut désactivée', pg.is_disabled('[data-a=catup][data-cat=Revenus]'))
    pg.click('[data-a=catdown][data-cat=Revenus]')
    k = pg.evaluate("() => catKeys()")
    check('descendre Revenus le place en deuxième', k[:2] == ['Logement', 'Revenus'], k)
    pg.click('[data-a=catup][data-cat=Divers]')
    k = pg.evaluate("() => catKeys()")
    check('monter Divers le place avant Finances', k.index('Divers') == k.index('Finances') - 1, k)
    check('aucune catégorie perdue ni dupliquée', sorted(k) == sorted(base) and len(k) == len(base), k)
    check('le choix est enregistré dans les données (donc synchronisé)', pg.evaluate("() => S.catOrder.length") == len(base))
    opts = pg.evaluate("() => catOptions('').match(/<option[^>]*>([^<]+)/g).map((x) => x.replace(/<option[^>]*>/, ''))")
    check('les listes de choix suivent le nouvel ordre', opts == k, opts)
    pg.reload()
    check('l’ordre des catégories survit à un rechargement', pg.evaluate("() => catKeys()") == k)
    pg.evaluate("([key, v]) => { const s = JSON.parse(localStorage.getItem(key)); s.catOrder = ['Divers', 'Inconnue', 'Divers']; localStorage.setItem(key, JSON.stringify(s)); }", [T.KEY, 0])
    pg.reload()
    k2 = pg.evaluate("() => catKeys()")
    check('une liste abîmée (inconnue, doublon) est nettoyée et complétée', k2[0] == 'Divers' and len(k2) == len(base) and 'Inconnue' not in k2, k2)
    check('aucune erreur JavaScript', not pg.errors, pg.errors)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        test_comptes(browser)
        test_categories(browser)
        browser.close()
    failed = [n for n, ok in T.RESULTS if not ok]
    print('\n%d vérifications, %d échec(s)' % (len(T.RESULTS), len(failed)))
    for n in failed:
        print('  ECHEC : ' + n)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
