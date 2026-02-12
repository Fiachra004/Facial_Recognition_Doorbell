from flask import Flask
from flask_login import LoginManager

from database import db as database, initialise_database, User
from logger import Logger, LogLevel
from services.services import PORT, run_services
import shared
from views import views


def main(development=False):
    app = Flask(
        __name__,
        static_folder="../frontend/dist/assets",
        template_folder="../frontend/dist",
    )

    app.config["SECRET_KEY"] = "group 6's super secret key"  # For forms
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///data.sqlite3"

    app.config["REMEMBER_COOKIE_SAMESITE"] = "None"
    app.config["REMEMBER_COOKIE_SECURE"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "None"
    app.config["SESSION_COOKIE_SECURE"] = True

    # Vapid keys for notification subscription
    app.config["VAPID_PUBLIC_KEY"] = (
        "BG2Ajbx_aNSi8u82e3AdwJ4kiEE5ksgBPONbwnR-Cz5o"
        "Yy4mdnTHdnJoLbvQ2jgTyqQooLzb1RSLoOP9t-JIXw4"
    )
    app.config["VAPID_PRIVATE_KEY"] = "FQzOTVIp_z6GEEOj9DqxmlV14dlR09EoA_OJbZDviXg"

    # Separated routes in views.py
    app.register_blueprint(views, url_prefix="/")

    database.init_app(app)
    shared.socketio.init_app(app)

    login_manager = LoginManager(app)

    @login_manager.user_loader
    def load_user(id):
        return database.session.get(User, id)

    initialise_database(app, database)

    # Run our services and features concurrently
    shared.socketio.start_background_task(run_services, app.config["VAPID_PRIVATE_KEY"])

    if development:
        Logger.set_log_level(LogLevel.DEBUG)
        Logger.debug("Development mode")
        context = (
            "certificates/myraspberrypi6server.duckdns.org/fullchain1.pem",
            "certificates/myraspberrypi6server.duckdns.org/privkey1.pem",
        )  # For HTTPS

        shared.socketio.run(
            app,
            host="0.0.0.0",  # Make this accessible from other devices
            port=PORT,
            allow_unsafe_werkzeug=True,  # Required to use websockets
            ssl_context=context,
        )
        return

    # For production, app will be passed into gunicorn
    return app


if __name__ == "__main__":
    main(development=True)
