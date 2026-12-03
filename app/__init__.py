"""VinciTasks : API de gestion de tâches (fil rouge du module CI/CD M1)."""
from flask import Flask

from app.config import Config
from app.db import init_db
from app.routes import bp

# En-têtes ajoutés à chaque réponse, pages d'erreur comprises (corrections du scan ZAP)
EN_TETES_DE_SECURITE = {
    # Le navigateur ne devine pas le type du contenu (ZAP 10021)
    "X-Content-Type-Options": "nosniff",
    # API JSON : aucune ressource à charger, aucun cadre ni formulaire autorisé (ZAP 10038).
    # base-uri, frame-ancestors et form-action ne se replient pas sur default-src (ZAP 10055)
    "Content-Security-Policy": (
        "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    ),
    # Les tâches ne sont gardées ni par le navigateur ni par un proxy
    "Cache-Control": "no-store",
    # Un autre site ne peut pas charger nos réponses en mode no-cors (ZAP 90004, Spectre)
    "Cross-Origin-Resource-Policy": "same-origin",
}


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    init_db(app)
    app.register_blueprint(bp)

    @app.after_request
    def ajouter_en_tetes_de_securite(response):
        for nom, valeur in EN_TETES_DE_SECURITE.items():
            response.headers[nom] = valeur
        return response

    return app
