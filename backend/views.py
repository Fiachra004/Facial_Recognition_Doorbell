from datetime import datetime
import os
import functools
import traceback

from flask import (
    Blueprint,
    jsonify,
    request,
    send_from_directory,
    session,
    current_app,
    send_file,
)
from flask_login import current_user, login_required, login_user, logout_user
from flask_socketio import disconnect, emit
from werkzeug.utils import secure_filename
import shutil

from database import User, Guest, db, reload_user_notification_data
from logger import Logger
import shared
from services.twofa import TOTPService

# Allows communication with the frontend

views = Blueprint(__name__, "views")


# Deals with paths defined in frontend, prevents reload errors
@views.route("/", methods=["GET"])
@views.route("/<path:path>", methods=["GET"])
def index(path=None):
    return send_from_directory("../frontend/dist", "index.html")


@views.route("/login", methods=["POST"])
def login():
    data = request.json

    if not data or "username" not in data or "password" not in data:
        return jsonify({"ERROR": "Missing username or password"}), 400

    user = User.query.filter_by(username=data["username"]).first()

    if user is None or not user.verify_password(data["password"]):
        return jsonify({"ERROR": "Invalid credentials"}), 401

    # Check if 2FA is enabled for this user
    if user.has_2fa_enabled():
        # If 2FA token is provided, verify it
        if "totp_token" in data:
            if not TOTPService.verify_totp(user.totp_secret, data["totp_token"]):
                return jsonify({"ERROR": "Invalid 2FA token"}), 401

            # If token is valid, proceed with login
            login_user(user, True)
            return jsonify({"INFO": "Login successful", "username": user.username}), 200
        else:
            # If 2FA is enabled but no token provided, tell client to request token
            # Store user ID in session for 2FA verification
            session["pending_user_id"] = user.id

            return jsonify({"INFO": "2FA required", "requires_2fa": True}), 200

    # If no 2FA, proceed with normal login
    login_user(user, True)

    return jsonify({"INFO": "Login successful", "username": user.username}), 200


@views.route("/check-auth")
def check_auth():
    if current_user.is_authenticated:
        return jsonify({"authenticated": True}), 200

    return jsonify({"authenticated": False}), 401


# points to service worker location during register
@views.route("/service_worker.js")
def service_worker():
    return send_from_directory(
        "../frontend/dist", "service_worker.js", mimetype="application/javascript"
    )


# returns public VAPID key for push subscription
@views.route("/get-public-vapid-key")
def public_vapid_key():
    return jsonify({"publicKey": current_app.config["VAPID_PUBLIC_KEY"]})


@views.route("/save-subscription", methods=["POST"])
def save_subscription():
    # Gets subsciption data
    data = request.get_json()
    subscription = data["subscription"]

    # Adds it to logged in user's database row
    current_user.add_subscription(
        subscription["endpoint"],
        subscription["keys"]["p256dh"],
        subscription["keys"]["auth"],
    )

    reload_user_notification_data()

    # Tell frontend success
    return jsonify({"success": True})


@views.route("/verify-2fa", methods=["POST"])
def verify_2fa():
    data = request.json

    if not data or "totp_token" not in data or "pending_user_id" not in session:
        return jsonify({"ERROR": "Missing token or no pending authentication"}), 400

    user_id = session["pending_user_id"]
    user = User.query.get(user_id)

    if not user:
        return jsonify({"ERROR": "User not found"}), 404

    if TOTPService.verify_totp(user.totp_secret, data["totp_token"]):
        login_user(user, True)
        session.pop("pending_user_id", None)  # Clear the pending user from session

        return jsonify({"INFO": "Login successful", "username": user.username}), 200
    else:
        return jsonify({"ERROR": "Invalid 2FA token"}), 401


@views.route("/setup-2fa", methods=["GET", "POST"])
@login_required
def setup_2fa():
    if request.method == "GET":
        # Generate new TOTP secret if user doesn't have one
        if not current_user.totp_secret:
            current_user.totp_secret = TOTPService.generate_secret()
            db.session.commit()

        # Generate QR code
        qr_code = TOTPService.generate_qr_code(
            current_user.totp_secret, current_user.username
        )

        return jsonify(
            {
                "secret": current_user.totp_secret,
                "qr_code": qr_code,
                "enabled": current_user.totp_enabled,
            }
        ), 200

    elif request.method == "POST":
        data = request.json

        if not data or "totp_token" not in data:
            return jsonify({"ERROR": "Missing token"}), 400

        # Verify the token before enabling 2FA
        if TOTPService.verify_totp(current_user.totp_secret, data["totp_token"]):
            current_user.totp_enabled = True
            db.session.commit()
            return jsonify({"INFO": "2FA enabled successfully"}), 200
        else:
            return jsonify({"ERROR": "Invalid token"}), 400


@views.route("/disable-2fa", methods=["POST"])
@login_required
def disable_2fa():
    data = request.json

    if not data or "password" not in data:
        return jsonify({"ERROR": "Password required to disable 2FA"}), 400

    if not current_user.verify_password(data["password"]):
        return jsonify({"ERROR": "Invalid password"}), 401

    current_user.totp_enabled = False
    db.session.commit()

    return jsonify({"INFO": "2FA disabled successfully"}), 200


@views.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    logout_user()

    return jsonify({"INFO": "Logged out"}), 200


@views.route("/register", methods=["POST"])
@login_required
def register_user():
    data = request.json

    if not data or "username" not in data or "password" not in data:
        return jsonify({"ERROR": "Missing username or password"}), 400

    # Validate username
    if len(data["username"]) < 3 or len(data["username"]) > 32:
        return jsonify({"ERROR": "Username must be between 3 and 32 characters"}), 400

    # Validate password
    if len(data["password"]) < 8:
        return jsonify({"ERROR": "Password must be at least 8 characters long"}), 400

    # Check for existing user
    if User.query.filter_by(username=data["username"]).first():
        return jsonify({"ERROR": "Username already exists"}), 409

    try:
        user_dir = os.path.join(".", "dataset", data["username"])
        os.makedirs(user_dir, exist_ok=True)

        User.signup(data["username"], data["password"], user_dir)

        return jsonify({"INFO": "Account created successfully"}), 201
    except Exception as e:
        return jsonify({"ERROR": f"Failed to create account: {str(e)}"}), 500


@views.route("/register-guest", methods=["POST"])
@login_required
def register_guest():
    data = request.json

    if not data or "forename" not in data or "surname" not in data:
        return jsonify({"ERROR": "Missing guest forename or surname"}), 400

    # Validate forename length
    if len(data["forename"]) < 1 or len(data["forename"]) > 32:
        return jsonify({"ERROR": "Forename must be between 1 and 32 characters"}), 400

    # Check for existing guest
    if Guest.query.filter_by(
        forename=data["forename"], surname=data["surname"]
    ).first():
        return jsonify({"ERROR": "Guest already exists"}), 409

    try:
        guest_dir = os.path.join(
            ".", "dataset", f"{data['forename']}_{data['surname']}"
        )
        os.makedirs(guest_dir, exist_ok=True)

        Guest.create_guest(data["forename"], data["surname"], guest_dir)

        return jsonify({"INFO": "Guest account created successfully"}), 201
    except Exception as e:
        return jsonify({"ERROR": f"Failed to create guest: {str(e)}"}), 500


@views.route("/view-accounts", methods=["GET"])
@login_required
def view_accounts():
    users = User.query.all()
    user_list = []

    for user in users:
        if user.username == "admin":
            continue

        user_dict = {
            "id": user.id,
            "username": user.username,
        }
        user_list.append(user_dict)

    return jsonify(user_list)


@views.route("/view-guests", methods=["GET"])
@login_required
def view_guests():
    guests = Guest.query.all()
    guest_list = []

    for guest in guests:
        guest_dict = {
            "id": guest.id,
            "forename": guest.forename,
            "surname": guest.surname,
        }
        guest_list.append(guest_dict)

    return jsonify(guest_list)


@views.route("/add-images", methods=["POST"])
@login_required
def add_images():
    try:
        # Debug information
        Logger.info("Form data received:" + str(request.form))
        Logger.info("Files received:" + str(list(request.files.keys())))

        if "userId" not in request.form:
            return jsonify({"ERROR": "Missing userId or username"}), 400

        if "forename" not in request.form or "surname" not in request.form:
            user_id = request.form.get("userId")
            username = request.form.get("username")
            Logger.info(f"Processing upload for user: {username}, ID: {user_id}")
            user_dir = os.path.join(".", "dataset", username)
        else:
            user_id = request.form.get("userId")
            forename = request.form.get("forename")
            surname = request.form.get("surname")
            Logger.info(
                f"Processing upload for user: {forename + surname}, ID: {user_id}"
            )
            user_dir = os.path.join(".", "dataset", forename + "_" + surname)

        Logger.info(f"User directory path: {user_dir}")

        # Create directory if it doesn't exist
        os.makedirs(user_dir, exist_ok=True)

        uploaded_files = []

        # Process all image files
        for key in request.files:
            file = request.files[key]
            if file and file.filename:
                # Ensure filename is safe
                filename = secure_filename(file.filename)

                # Create a unique filename
                base, ext = os.path.splitext(filename)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                unique_filename = f"{base}_{timestamp}{ext}"

                file_path = os.path.join(user_dir, unique_filename)
                Logger.info(f"Saving file to: {file_path}")

                # Save the file
                file.save(file_path)
                uploaded_files.append(unique_filename)

        if not uploaded_files:
            return jsonify({"WARNING": "No files were uploaded"}), 200

        return jsonify(
            {
                "INFO": f"Successfully uploaded {len(uploaded_files)} images",
                "uploaded": uploaded_files,
            }
        ), 201

    except Exception as e:
        Logger.warning(f"ERROR in add_images: {str(e)}")
        traceback.print_exc()

        return jsonify({"ERROR": f"Server error: {str(e)}"}), 500


@views.route("/view-images", methods=["GET", "POST"])
@login_required
def view_images():
    try:
        # Accept JSON or form data
        data = request.get_json() if request.is_json else request.form

        if not data:
            return jsonify({"ERROR": "No data provided"}), 400

        # Determine user type: guest (forename + surname) or support account (username)
        if "forename" in data and "surname" in data:
            forename = data["forename"]
            surname = data["surname"]
            folder_name = f"{forename}_{surname}"
        elif "username" in data:
            folder_name = data["username"]
        else:
            return jsonify({"ERROR": "Missing valid account details"}), 400

        user_dir = os.path.join(".", "dataset", folder_name)

        if not os.path.exists(user_dir):
            return jsonify({"ERROR": "User directory not found"}), 404

        # Filter valid image files
        valid_exts = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
        images = [
            f
            for f in os.listdir(user_dir)
            if os.path.isfile(os.path.join(user_dir, f))
            and f.lower().endswith(valid_exts)
        ]

        image_urls = [f"/dataset/{folder_name}/{img}" for img in images]

        return jsonify(
            {
                "INFO": f"Found {len(images)} images for user: {folder_name}",
                "images": image_urls,
            }
        ), 200

    except Exception as e:
        Logger.warning(f"ERROR in view_images: {str(e)}")
        import traceback

        traceback.print_exc()
        return jsonify({"ERROR": f"Server error: {str(e)}"}), 500


@views.route("/delete-image", methods=["POST"])
@login_required
def delete_image():
    try:
        # Get JSON data from request
        data = request.get_json() if request.is_json else request.form

        if not data:
            return jsonify({"ERROR": "No data provided"}), 400

        # Determine user type: guest (forename + surname) or support account (username)
        if "forename" in data and "surname" in data:
            forename = data["forename"]
            surname = data["surname"]
            folder_name = f"{forename}_{surname}"
        elif "username" in data:
            folder_name = data["username"]
        else:
            return jsonify({"ERROR": "Missing valid account details"}), 400

        user_dir = os.path.join(".", "dataset", folder_name)

        # Secure the filename and construct path
        safe_filename = secure_filename(data["filename"])
        file_path = os.path.join(user_dir, safe_filename)

        # Verify the file exists
        if not os.path.exists(file_path):
            return jsonify({"error": "File not found"}), 404

        # Delete the file
        os.remove(file_path)

        return jsonify(
            {
                "success": True,
                "message": "Image deleted successfully",
                "filename": safe_filename,
            }
        ), 200

    except Exception as e:
        # Log the full error for debugging
        current_app.logger.error(f"Error deleting image: {str(e)}", exc_info=True)
        return jsonify({"error": "Internal server error", "details": str(e)}), 500


@views.route("/recordings")
@login_required
def list_recordings():
    try:
        recordings_dir = os.path.join(".", "recordings")
        if not os.path.exists(recordings_dir):
            return jsonify({"ERROR": "Recordings directory not found"}), 404

        # Get all recording filenames
        recordings = [
            f
            for f in os.listdir(recordings_dir)
            if os.path.isfile(os.path.join(recordings_dir, f))
            and f.lower().endswith(".webm")
        ]

        # Sort recordings by modification time (newest first)
        recordings_with_time = []
        for rec in recordings:
            file_path = os.path.join(recordings_dir, rec)
            # Get file modification time from metadata
            mod_time = os.path.getmtime(file_path)
            recordings_with_time.append((rec, mod_time))

        # Sort by modification time (newest first)
        recordings_with_time.sort(key=lambda x: x[1], reverse=True)

        # Create URLs for each recording
        recording_data = []
        for rec, mod_time in recordings_with_time:
            # Format the date from file metadata
            try:
                # Convert timestamp to datetime and format
                formatted_date = datetime.fromtimestamp(mod_time).strftime(
                    "%B %d, %Y %H:%M:%S"
                )
            except:
                # Fallback to filename if metadata extraction fails
                try:
                    date_str = rec.split(".")[0]  # Remove extension
                    formatted_date = datetime.strptime(
                        date_str, "%Y-%m-%d_%H-%M-%S"
                    ).strftime("%B %d, %Y %H:%M:%S")
                except:
                    formatted_date = "Unknown date"

            recording_data.append(
                {
                    "filename": rec,
                    "url": f"/recording/{rec}",
                    "date": formatted_date,
                    "timestamp": mod_time,  # Include raw timestamp for sorting on frontend if needed
                }
            )

        return jsonify({"recordings": recording_data}), 200
    except Exception as e:
        Logger.warning(f"ERROR in list_recordings: {str(e)}")
        traceback.print_exc()
        return jsonify({"ERROR": f"Server error: {str(e)}"}), 500


@views.route("/recording/<filename>")
@login_required
def serve_recording(filename):
    # Ensure the filename is safe
    try:
        safe_filename = secure_filename(filename)

        # Get the file path
        file_path = os.path.join(".", "recordings", safe_filename)

        if not os.path.exists(file_path):
            return "Recording not found", 404

        # Return the video file with appropriate mimetype
        if file_path.lower().endswith(".webm"):
            return send_file(file_path, mimetype="video/webm")
        else:
            return send_file(file_path, mimetype="video/x-msvideo")
    except Exception as e:
        Logger.warning(f"ERROR in serve_recording: {str(e)}")
        traceback.print_exc()
        return "Error serving recording", 500


@views.route("/delete-recording", methods=["POST"])
@login_required
def delete_recording():
    try:
        data = request.get_json()

        if not data or "filename" not in data:
            return jsonify({"ERROR": "Missing filename"}), 400

        # Ensure the filename is safe
        safe_filename = secure_filename(data["filename"])

        # Get the file path
        file_path = os.path.join(".", "recordings", safe_filename)

        if not os.path.exists(file_path):
            return jsonify({"ERROR": "Recording not found"}), 404

        # Delete the file
        os.remove(file_path)

        return jsonify({"INFO": "Recording deleted successfully"}), 200
    except Exception as e:
        Logger.warning(f"ERROR in delete_recording: {str(e)}")
        traceback.print_exc()
        return jsonify({"ERROR": f"Server error: {str(e)}"}), 500


@views.route("/dataset/<username>/<filename>")
@login_required
def user_image(username, filename):
    try:
        # Ensure the filename is safe
        safe_filename = secure_filename(filename)

        # Get the file path
        file_path = os.path.join(".", "dataset", username, safe_filename)

        if not os.path.exists(file_path):
            return "Image not found", 404

        # Determine the correct MIME type
        mimetype = None

        if filename.lower().endswith(".jpg") or filename.lower().endswith(".jpeg"):
            mimetype = "image/jpeg"
        elif filename.lower().endswith(".png"):
            mimetype = "image/png"
        elif filename.lower().endswith(".gif"):
            mimetype = "image/gif"
        elif filename.lower().endswith(".bmp"):
            mimetype = "image/bmp"
        elif filename.lower().endswith(".webp"):
            mimetype = "image/webp"

        # Return the file
        return send_file(file_path, mimetype=mimetype)
    except Exception as e:
        Logger.warning(f"ERROR in user_image: {str(e)}")
        traceback.print_exc()

        return "Error serving image", 500


@views.route("/delete-account", methods=["DELETE"])
@login_required
def delete_account():
    data = request.json

    if not data or "id" not in data:
        return jsonify({"ERROR": "Missing user ID"}), 400

    try:
        # Convert ID to integer to ensure correct type
        user_id = int(data["id"])
        user = User.query.filter_by(id=user_id).first()

        if not user:
            return jsonify({"ERROR": "User not found"}), 404

        # Prevent deletion of admin account
        if user.username == "admin":
            return jsonify({"ERROR": "Cannot delete admin account"}), 403

        # Prevent user from being logged in but deleted
        if user.id == current_user.id:
            return jsonify(
                {"ERROR": "Cannot delete your own account while logged in"}
            ), 400

        user_dir = os.path.join("dataset", data["username"])
        shutil.rmtree(user_dir)

        db.session.delete(user)
        db.session.commit()

        return jsonify({"INFO": "Account deleted successfully"}), 200
    except Exception as e:
        db.session.rollback()
        # Log the error for debugging
        Logger.warning(f"Error deleting account: {str(e)}")

        return jsonify({"ERROR": f"Failed to delete account: {str(e)}"}), 500


@views.route("/delete-guest", methods=["DELETE"])
@login_required
def delete_delete_guest():
    data = request.json

    if not data or "id" not in data:
        return jsonify({"ERROR": "Missing user ID"}), 400

    try:
        # Convert ID to integer to ensure correct type
        user_id = int(data["id"])
        guest = Guest.query.filter_by(id=user_id).first()
        print(guest)

        if not guest:
            return jsonify({"ERROR": "User not found"}), 404

        user_dir = os.path.join("dataset", data["forename"] + "_" + data["surname"])
        shutil.rmtree(user_dir)

        db.session.delete(guest)
        db.session.commit()

        return jsonify({"INFO": "Account deleted successfully"}), 200
    except Exception as e:
        db.session.rollback()
        # Log the error for debugging
        Logger.warning(f"Error deleting account: {str(e)}")

        return jsonify({"ERROR": f"Failed to delete account: {str(e)}"}), 500


# Using websockets to send a frame of live video
# Requires javascript to send request on client, see frontend/src/App.jsx
def authenticated_only(f):
    @functools.wraps(f)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            disconnect()
        else:
            return f(*args, **kwargs)

    return wrapped


@shared.socketio.on("request_video")
@authenticated_only
def request_video(_):
    frame = shared.peek_camera_frame()

    if frame is not None:
        emit("video", frame)


# #Commented out for eventual removal

# @views.route("/test-notification")
# def sendNotification():
#     try:
#         # sends notification
#         webpush(
#             subscription_info={
#                 "endpoint": current_user.endpoint,
#                 "keys": {"p256dh": current_user.p256dh, "auth": current_user.auth},
#             },
#             # actual message
#             data=json.dumps({"message": "Bob is at your door!"}),
#             vapid_private_key=current_app.config["VAPID_PRIVATE_KEY"],
#             vapid_claims={
#                 "sub": "mailto:WilkesJ5@cardiff.ac.uk",
#             },
#         )
#         # indicate success
#         return "", 200

#     except WebPushException as ex:
#         print(repr(ex))
#         return "", 400
#     # indicate fault
#     return "", 500
