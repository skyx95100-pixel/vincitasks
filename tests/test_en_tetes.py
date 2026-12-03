"""Test de non-régression du DAST (TP 4) : en-têtes de sécurité sur chaque réponse.

Il échoue tant que l'application n'ajoute pas les en-têtes que ZAP réclame.
"""
import pytest

ROUTES = [
    ("get", "/health", None, 200),
    ("get", "/tasks", None, 200),
    ("post", "/tasks", {"title": "Vérifier les en-têtes"}, 201),
    ("post", "/tasks", {"title": ""}, 400),
    ("get", "/tasks/search?q=test", None, 200),
    # Pages d'erreur : ZAP visite /, /robots.txt et /sitemap.xml, qui renvoient 404
    ("get", "/robots.txt", None, 404),
]


@pytest.mark.parametrize("methode, url, corps, statut", ROUTES)
def test_en_tetes_de_securite_sur_chaque_reponse(client, methode, url, corps, statut):
    options = {"json": corps} if corps is not None else {}
    resp = getattr(client, methode)(url, **options)

    assert resp.status_code == statut
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    csp = resp.headers.get("Content-Security-Policy", "")
    # base-uri, frame-ancestors et form-action ne se replient pas sur default-src (ZAP 10055)
    for directive in ("default-src", "base-uri", "frame-ancestors", "form-action"):
        assert f"{directive} 'none'" in csp
    assert resp.headers.get("Cache-Control") == "no-store"
    assert resp.headers.get("Cross-Origin-Resource-Policy") == "same-origin"
