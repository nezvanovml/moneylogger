import datetime

from flask import Response, Blueprint, request
from backend.extensions import db
from backend.auth.models import User
from backend.auth.decorators import is_authorized
from backend.auth.utils import (
    check_password_was_not_used_earlier,
    get_current_user,
    add_role,
    add_role_for_user,
    add_user,
)
import json
import hashlib
import random
import re

auth = Blueprint("auth", __name__)


@auth.route("/checkauth", methods=["GET"])
@is_authorized()
def checkauth():
    return Response(
        json.dumps({"status": "SUCCESS", "description": "Token is correct."}),
        mimetype="application/json",
        status=200,
    )


@auth.route("/login", methods=["POST"])
def login():
    if not request.is_json:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "Provide correct JSON structure."}
            ),
            mimetype="application/json",
            status=400,
        )
    data = request.get_json()
    if data:
        email = data.get("email")
        password = data.get("password", " ")
        if len(password) > 0:
            user = User.query.filter(
                User.password == hashlib.sha256(password.encode("utf-8")).hexdigest(),
                User.email == email,
            ).first()
            if user:
                if not user.token or len(user.token) != 64:
                    user.token = hashlib.sha256(
                        str(random.getrandbits(256)).encode("utf-8")
                    ).hexdigest()
                    db.session.commit()
                return Response(
                    json.dumps({"status": "SUCCESS", "token": user.token}),
                    mimetype="application/json",
                    status=200,
                )
    return Response(
        json.dumps({"status": "ERROR", "description": "check provided credentials."}),
        mimetype="application/json",
        status=404,
    )


@auth.route("/destroy_token", methods=["POST"])
@is_authorized()
def destroy_token():
    token = request.headers.get("Authorization", None)
    if token:
        user = User.query.filter(User.token == token).first()
        if user:
            user.token = None
            db.session.commit()
            return Response(
                json.dumps({"status": "SUCCESS", "description": "token destroyed."}),
                mimetype="application/json",
                status=200,
            )
    return Response(
        json.dumps({"status": "ERROR", "description": "check provided credentials."}),
        mimetype="application/json",
        status=404,
    )


@auth.route("/change_password", methods=["POST"])
@is_authorized()
def change_password():

    if not request.is_json:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "Provide correct JSON structure."}
            ),
            mimetype="application/json",
            status=400,
        )
    data = request.get_json()
    if data:
        old_password = data.get("old_password", None)
        new_password = data.get("new_password", None)
        user_id = get_current_user()

        if not old_password or not new_password:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Passwords not provided."}
                ),
                mimetype="application/json",
                status=400,
            )
        user = User.query.filter(
            User.id == user_id,
            User.password == hashlib.sha256(old_password.encode("utf-8")).hexdigest(),
        ).first()
        if user and len(new_password) > 0 and len(old_password) > 0:
            pattern = r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)[A-Za-z\d]{8,}$"  # от 8 символов в разном регистре с цифрами
            hashed_password = hashlib.sha256(new_password.encode("utf-8")).hexdigest()
            if re.match(pattern, new_password) is None:
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "Password not matches security policy.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )
            elif check_password_was_not_used_earlier(
                hashed_password, user.password_previous
            ):
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "Password was used earlier.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )
            user.password = hashed_password
            if not user.password_previous:
                user.password_previous = hashed_password
            else:
                user.password_previous = f"{user.password_previous};{hashed_password}"
            try:
                db.session.commit()
            except Exception as error:
                db.session.rollback()
                return Response(
                    json.dumps({"status": "ERROR", "description": error}),
                    mimetype="application/json",
                    status=500,
                )
            else:
                return Response(
                    json.dumps(
                        {"status": "SUCCESS", "description": "Password changed."}
                    ),
                    mimetype="application/json",
                    status=201,
                )
        return Response(
            json.dumps({"status": "ERROR", "description": "Old password not matches."}),
            mimetype="application/json",
            status=400,
        )
    return Response(
        json.dumps({"status": "ERROR", "description": "check provided data format."}),
        mimetype="application/json",
        status=400,
    )


@auth.route("/register", methods=["PUT"])
def register():
    if not request.is_json:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "Provide correct JSON structure."}
            ),
            mimetype="application/json",
            status=400,
        )
    data = request.get_json()
    if data:
        email = data.get("email", None)
        if not email:
            return Response(
                json.dumps({"status": "ERROR", "description": "email not provided."}),
                mimetype="application/json",
                status=400,
            )
        if email:
            if not re.fullmatch(r"[^@]+@[^@]+\.[^@]+", email):
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "Incorrect format of email.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )
            user = User.query.filter(User.email == email).first()
            if user:
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "User with this email already registered.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )

        password = data.get("password", None)
        if not password:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "password not provided."}
                ),
                mimetype="application/json",
                status=400,
            )

        pattern = r"^(?=.*?[a-z])(?=.*?[A-Z])(?=.*?[0-9])(?=.*?[#%]).{8,32}$"  # от 8 символов в разном регистре с цифрами
        if re.match(pattern, password) is None:
            return Response(
                json.dumps(
                    {
                        "status": "ERROR",
                        "description": "Password not matches security policy.",
                    }
                ),
                mimetype="application/json",
                status=400,
            )

        first_name = data.get("first_name", None)
        if not first_name:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "first_name not provided."}
                ),
                mimetype="application/json",
                status=400,
            )
        last_name = data.get("last_name", None)
        if not last_name:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "last_name not provided."}
                ),
                mimetype="application/json",
                status=400,
            )

        birthdate = data.get("birthdate", None)

        try:
            birthdate = datetime.datetime.strptime(birthdate, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                json.dumps(
                    {
                        "status": "ERROR",
                        "description": "Incorrect format of birthdate. Must be YYYY-MM-DD.",
                    }
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "birthdate not provided."}
                ),
                mimetype="application/json",
                status=400,
            )

        user = add_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            birthdate=birthdate,
        )
        user_role = add_role("USER")
        result = False
        if user_role and user:
            result = add_role_for_user(user, user_role)

        if result:
            return Response(
                json.dumps({"status": "SUCCESS", "description": "CREATED"}),
                mimetype="application/json",
                status=201,
            )
        else:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Undefined error adding user."}
                ),
                mimetype="application/json",
                status=500,
            )
    else:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "check provided data format."}
            ),
            mimetype="application/json",
            status=400,
        )


@auth.route("/user", methods=["GET", "POST"])
@is_authorized()
def user_info():
    if request.method == "GET":
        user = User.query.filter(User.id == get_current_user()).first()
        if user:
            result = {
                "id": user.id,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "gender": user.gender,
                "birthdate": user.birthdate.strftime("%Y-%m-%d"),
            }
            return Response(json.dumps(result), mimetype="application/json", status=200)
        else:
            return Response(
                json.dumps({"status": "ERROR", "description": "User not found."}),
                mimetype="application/json",
                status=404,
            )
    elif request.method == "POST":
        need_update = False
        user = User.query.filter(User.id == get_current_user()).first()
        if not user:
            return Response(
                json.dumps({"status": "ERROR", "description": "User not found."}),
                mimetype="application/json",
                status=404,
            )

        # email = request.args.get('email', None)
        # if email:
        #     if not re.fullmatch(r"[^@]+@[^@]+\.[^@]+", email):
        #         return Response(json.dumps({'status': 'ERROR', 'description': f"Incorrect format of email."}),
        #                         mimetype="application/json",
        #                         status=400)
        #     user.email = email
        #     need_update = True

        first_name = request.args.get("first_name", None)
        if first_name:
            user.first_name = first_name
            need_update = True

        last_name = request.args.get("last_name", None)
        if last_name:
            user.last_name = last_name
            need_update = True

        gender = request.args.get("gender", None)
        if gender:
            if gender == "male":
                user.gender = "male"
                need_update = True
            elif gender == "female":
                user.gender = "female"
                need_update = True
            else:
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "Incorrect format of gender. Must be male/female.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )

        birthdate = request.args.get("birthdate", None)
        if birthdate:
            try:
                date = datetime.datetime.strptime(birthdate, "%Y-%m-%d").date()
            except ValueError:
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "Incorrect format of birthdate. Must be YYYY-MM-DD.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )
            user.birthdate = date
            need_update = True
        if need_update:
            try:
                db.session.commit()
            except Exception as error:
                db.session.rollback()
                return Response(
                    json.dumps({"status": "ERROR", "description": error}),
                    mimetype="application/json",
                    status=500,
                )
            return Response(
                json.dumps(
                    {"status": "SUCCESS", "description": "UPDATED", "id": user.id}
                ),
                mimetype="application/json",
                status=201,
            )
        else:
            return Response(
                json.dumps({"status": "ERROR", "description": "No data for update"}),
                mimetype="application/json",
                status=400,
            )
    else:
        return Response(
            json.dumps({"status": "ERROR", "description": "Method not allowed."}),
            mimetype="application/json",
            status=405,
        )
