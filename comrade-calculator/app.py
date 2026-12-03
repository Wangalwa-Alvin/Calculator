import os
from flask import Flask
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from models import db, User

login_manager = LoginManager()
login_manager.login_view = "main.login"
csrf = CSRFProtect()


def create_app(config=None):
    app = Flask(__name__)
    uri = os.environ.get("DATABASE_URL", "sqlite:///comrade.db")
    if uri.startswith("postgres://"):  # older providers use this prefix
        uri = uri.replace("postgres://", "postgresql://", 1)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        SQLALCHEMY_DATABASE_URI=uri,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if config:
        app.config.update(config)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from routes import bp
    app.register_blueprint(bp)
    with app.app_context():
        db.create_all()
    return app


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


if __name__ == "__main__":
    create_app().run(debug=True)
