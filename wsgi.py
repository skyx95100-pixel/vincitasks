from app import create_app

app = create_app()

if __name__ == "__main__":
    # Serveur de développement uniquement (en production : gunicorn, voir Dockerfile).
    # Écoute seulement sur la machine locale, sans le mode debug
    # (le débogueur Werkzeug permet d'exécuter du code Python depuis le navigateur).
    app.run(host="127.0.0.1", port=8000)
