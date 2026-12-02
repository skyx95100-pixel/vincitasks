"""Tests de non-régression des failles corrigées au TP3C (étape 9).

Chaque test échoue sur l'ancien code (faille présente) et passe sur le code
corrigé. S'il redevient rouge un jour, c'est que la faille est revenue.
"""
import ast
from pathlib import Path

WSGI = Path(__file__).resolve().parent.parent / "wsgi.py"


# --- Injection SQL dans /tasks/search (Bandit B608, Semgrep tainted-sql-string)

def test_recherche_injection_sql_ne_renvoie_rien(client):
    client.post("/tasks", json={"title": "Configurer la CI"})
    client.post("/tasks", json={"title": "Tâche secrète"})
    # Avec la concaténation, la requête devenait :
    #   ... WHERE title LIKE '%' OR '1'='1%'  -> toutes les tâches
    resp = client.get("/tasks/search", query_string={"q": "' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_recherche_caracteres_speciaux_sans_erreur(client):
    # Une apostrophe seule cassait la requête SQL (erreur 500)
    client.post("/tasks", json={"title": "L'API de tâches"})
    resp = client.get("/tasks/search", query_string={"q": "L'API"})
    assert resp.status_code == 200
    assert [t["title"] for t in resp.get_json()] == ["L'API de tâches"]


# --- Désérialisation YAML dans /tasks/import (Bandit B506, Semgrep avoid-pyyaml-load)

def test_import_yaml_refuse_objet_python(client):
    # Avec yaml.Loader, ce document EXÉCUTE la commande os.system("true")
    # (une commande inoffensive ici, mais ça pourrait être n'importe quoi)
    doc = '!!python/object/apply:os.system ["true"]'
    resp = client.post("/tasks/import", data=doc, content_type="application/x-yaml")
    assert resp.status_code == 400


def test_import_yaml_liste_simple_fonctionne(client):
    resp = client.post(
        "/tasks/import", data="- Tâche A\n- Tâche B\n", content_type="application/x-yaml"
    )
    assert resp.status_code == 201
    assert resp.get_json()["imported"] == 2
    assert [t["title"] for t in client.get("/tasks").get_json()] == ["Tâche A", "Tâche B"]


def test_import_yaml_refuse_autre_chose_qu_une_liste(client):
    resp = client.post(
        "/tasks/import", data="titre: pas une liste", content_type="application/x-yaml"
    )
    assert resp.status_code == 400


# --- Serveur de développement (Bandit B104, Semgrep avoid_app_run_with_bad_host)

def _appel_app_run():
    """Renvoie les arguments nommés de l'appel app.run(...) dans wsgi.py."""
    arbre = ast.parse(WSGI.read_text(encoding="utf-8"))
    for noeud in ast.walk(arbre):
        if (
            isinstance(noeud, ast.Call)
            and isinstance(noeud.func, ast.Attribute)
            and noeud.func.attr == "run"
        ):
            return {k.arg: k.value for k in noeud.keywords}
    return {}


def test_serveur_dev_sans_debug():
    debug = _appel_app_run().get("debug")
    assert not (isinstance(debug, ast.Constant) and debug.value is True)


def test_serveur_dev_pas_sur_toutes_les_interfaces():
    host = _appel_app_run().get("host")
    assert not (isinstance(host, ast.Constant) and host.value == "0.0.0.0")
