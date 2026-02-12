from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

import shared

# Defines login details for user and allowing verification
db = SQLAlchemy()


class User(db.Model, UserMixin):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), unique=True)
    password_hash = db.Column(db.String(64))
    face_directory = db.Column(db.String(64), nullable=True)
    # For 2fa
    totp_secret = db.Column(db.String(32), nullable=True)
    totp_enabled = db.Column(db.Boolean, default=False)
    # For notifications
    noti_enabled = db.Column(db.Boolean())
    noti_endpoint = db.Column(db.String(32))
    noti_p256dh = db.Column(db.String(32))
    noti_auth = db.Column(db.String(32))

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_2fa_enabled(self):
        return self.totp_enabled and self.totp_secret is not None

    def signup(username, password, face_directory):
        password_hash = generate_password_hash(password)
        new_user = User(
            username=username,
            password_hash=password_hash,
            face_directory=face_directory,
        )
        db.session.add(new_user)
        db.session.commit()

        return new_user

    def add_subscription(self, endpoint, p256dh, auth):
        self.noti_enabled = True
        self.noti_endpoint = endpoint
        self.noti_p256dh = p256dh
        self.noti_auth = auth

        db.session.commit()

class Guest(db.Model, UserMixin):
    __tablename__ = "guest"
    id = db.Column(db.Integer, primary_key=True)
    forename = db.Column(db.String(32))
    surname = db.Column(db.String(64))
    face_directory = db.Column(db.String(64), nullable=True)

    def create_guest(forename, surname, face_directory):
        new_guest = Guest(
            forename=forename,
            surname=surname,
            face_directory=face_directory,
        )
        db.session.add(new_guest)
        db.session.commit()


# Ensuring the admin account is available to login to for testing
def initialise_database(app, database):
    admin_id = 0
    admin_username = "admin"
    admin_password_hash = generate_password_hash("admin")

    with app.app_context():
        database.create_all()

        if User.query.filter_by(id=admin_id).first() is None:
            database.session.add(
                User(
                    id=admin_id,
                    username=admin_username,
                    password_hash=admin_password_hash,
                )
            )

        database.session.commit()

        reload_user_notification_data()


# Get required subscription info to push notifications
def reload_user_notification_data():
    users = User.query.all()

    for user in users:
        with shared.user_notification_data_lock:
            shared.user_notification_data.clear()

            for user in users:
                if not user.noti_enabled:
                    continue

                subscription_info = {
                    "endpoint": user.noti_endpoint,
                    "keys": {
                        "p256dh": user.noti_p256dh,
                        "auth": user.noti_auth,
                    },
                }

                shared.user_notification_data.append(subscription_info)
