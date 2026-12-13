from flask import request
from backend.auth.models import User, Role, userxrole
from backend.extensions import db
from sqlalchemy.sql import select, delete

import hashlib


def add_user(email, password, first_name, last_name, birthdate, active=True):
    user = User.query.filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            password=hashlib.sha256(password.encode("utf-8")).hexdigest(),
            first_name=first_name,
            last_name=last_name,
            active=active,
            birthdate=birthdate,
        )
        try:
            db.session.add(user)
            db.session.commit()
        except Exception:
            db.session.rollback()
            return False
        else:
            return user.id
    return user.id


def add_role(name, humanreadablename=""):
    role = Role.query.filter(Role.name == name).first()
    if not role:
        role = Role(name=name, humanreadablename=humanreadablename)
        try:
            db.session.add(role)
            db.session.commit()
        except Exception:
            db.session.rollback()
            return False
        else:
            return role.id
    return role.id


def add_role_for_user(user_id, role_id):
    user = User.query.filter(User.id == user_id).first()
    role = Role.query.filter(Role.id == role_id).first()
    if user and role:
        conn = db.engine.connect()
        result = conn.execute(
            select(userxrole).where(
                userxrole.c.user == user.id, userxrole.c.role == role.id
            )
        )
        if not result.fetchone():
            conn.execute(userxrole.insert().values(user=user.id, role=role.id))
            return True
        else:
            return False
    else:
        return False


def remove_role_for_user(user_id, role_id):
    user = User.query.filter(User.id == user_id).first()
    role = Role.query.filter(Role.id == role_id).first()
    if user and role:
        conn = db.engine.connect()
        result = conn.execute(
            select(userxrole).where(
                userxrole.c.user == user.id, userxrole.c.role == role.id
            )
        )
        if result.fetchone():
            conn.execute(
                delete(userxrole).where(
                    userxrole.c.user == user.id, userxrole.c.role == role.id
                )
            )
            return True
        else:
            return False
    else:
        return False


def get_current_user():
    token = request.headers.get("Authorization", None)
    if token:
        user = User.query.filter(User.token == token).first()
        if user:
            return user.id
    return None


def check_password_was_not_used_earlier(current_hash, previous_hashes):
    if not previous_hashes or not current_hash:
        return False
    hashes = previous_hashes.split(";")
    for current in hashes:
        if current_hash == current:
            return True
    return False


def check_list1_is_in_list2(list1, list2):
    for item in list1:
        if item not in list2:
            return False
    return True
