import datetime

from backend.extensions import db


class Transactions(db.Model):
    __tablename__ = "transactions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"))
    date_of_spent = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    sum = db.Column(db.Float, nullable=False, default=0.0)
    comment = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return "Transaction %r" % self.id


class Categories(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    name = db.Column(db.String(30), nullable=False)
    income = db.Column(db.Boolean, default=False)
    description = db.Column(db.Text, nullable=True)
    transactions = db.relationship("Transactions", backref="Category", lazy=True)

    def __repr__(self):
        return "Category %r" % self.name
