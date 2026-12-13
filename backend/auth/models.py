import datetime

from backend.extensions import db

userxrole = db.Table('userxrole',
                     db.Column('user', db.Integer, db.ForeignKey('user.id'), primary_key=True),
                     db.Column('role', db.Integer, db.ForeignKey('role.id'), primary_key=True)
                     )


class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(30), unique=True, nullable=False)
    password = db.Column(db.String(64), unique=False, nullable=False)
    password_previous = db.Column(db.Text, nullable=True)
    token = db.Column(db.String(64), unique=True, nullable=True)
    active = db.Column(db.Boolean, default=True)
    roles = db.relationship('Role', secondary=userxrole)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    gender = db.Column(db.String(30), default=None)
    birthdate = db.Column(db.DateTime, nullable=False)

    def __repr__(self):
        return 'User %r' % self.email


class Role(db.Model):
    __tablename__ = 'role'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    humanreadablename = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return 'Role %r' % self.name


