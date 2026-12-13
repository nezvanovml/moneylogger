import os
from flask import Flask
import yaml
import backend as app_root
from backend.extensions import db, migrate
from logging.config import dictConfig

APP_ROOT_FOLDER = os.path.abspath(os.path.dirname(app_root.__file__))

# logger configuration
dictConfig(
    {
        "version": 1,
        "formatters": {
            "default": {
                "format": "[%(asctime)s] %(levelname)s in %(funcName)s (%(filename)s): %(message)s",
            }
        },
        "handlers": {
            "wsgi": {
                "class": "logging.StreamHandler",
                "stream": "ext://flask.logging.wsgi_errors_stream",
                "formatter": "default",
            }
        },
        "root": {"level": "INFO", "handlers": ["wsgi"]},
    }
)


def get_config(config):
    path = os.path.join(APP_ROOT_FOLDER, "config", f"{config}.yaml")
    with open(path) as f:
        print(f"Loading setting from: {path}")
        config = yaml.safe_load(f)
    return config


def create_app():
    app = Flask(__name__)

    # here must be imported & declared all blueprints
    from backend.auth.views import auth

    app.register_blueprint(auth, url_prefix="/api/v1/auth")
    from backend.money.views import money

    app.register_blueprint(money, url_prefix="/api/v1/money")

    config_path = os.path.join(APP_ROOT_FOLDER, "config", "config.py")
    app.logger.info(f"Loading setting from: {config_path}")
    app.config.from_pyfile(config_path)

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "")

    # here must be imported all models
    import backend.auth.models
    import backend.money.models

    # DB initialization
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        f'postgresql://{app.config.get("POSTGRES_USER")}:{os.environ.get("POSTGRES_PASSWORD", "")}@{app.config.get("POSTGRES_HOST")}:{app.config.get("POSTGRES_PORT")}/{app.config.get("POSTGRES_DATABASE")}'
    )

    db.init_app(app)

    # Migrate initialization
    migrate.init_app(app, db)

    with app.app_context():
        import backend.middleware
    return app
