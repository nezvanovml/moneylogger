from flask import request
from backend.auth.models import User, Role, userxrole
from flask import Response
from functools import wraps
import json
from backend.auth.utils import get_current_user, check_list1_is_in_list2


def have_roles(needed_roles):
    def wrapper(fn):
        @wraps(fn)
        def decorated_function(*args, **kwargs):
            token = request.headers.get("Authorization", None)
            if token:
                actual_roles = []
                roles = (
                    Role.query.join(userxrole, userxrole.columns.role == Role.id)
                    .join(User, User.id == userxrole.columns.employee)
                    .filter(User.token == token, User.active == "t")
                    .all()
                )
                for role in roles:
                    actual_roles.append(role.name)
                if check_list1_is_in_list2(needed_roles, actual_roles):
                    return fn(*args, **kwargs)
                else:
                    return Response(
                        json.dumps(
                            {
                                "status": "UNAUTHORIZED",
                                "description": "You have no permissions to perform request.",
                            }
                        ),
                        mimetype="application/json",
                        status=401,
                    )
            return Response(
                json.dumps(
                    {
                        "status": "UNAUTHORIZED",
                        "description": "You must authenticate first to perform request.",
                    }
                ),
                mimetype="application/json",
                status=401,
            )

        return decorated_function

    return wrapper


def is_authorized():
    def wrapper(fn):
        @wraps(fn)
        def decorated_function(*args, **kwargs):
            if get_current_user():
                return fn(*args, **kwargs)
            return Response(
                json.dumps(
                    {
                        "status": "UNAUTHORIZED",
                        "description": "You must authenticate first to perform request.",
                    }
                ),
                mimetype="application/json",
                status=401,
            )

        return decorated_function

    return wrapper
