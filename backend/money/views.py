import datetime

from flask import Response, Blueprint, request, current_app as app
from backend.extensions import db
from backend.auth.models import User
from backend.auth.decorators import is_authorized
from backend.auth.utils import get_current_user
from .models import Categories, Transactions
from .utils import allowed_file
import json
import hashlib
import os
import uuid
import csv
import io

money = Blueprint("money", __name__)


@money.route("/clear_all", methods=["DELETE"])
@is_authorized()
def clear_all():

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
        password = data.get("password", None)
        user_id = get_current_user()

        if not password:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Password not provided."}
                ),
                mimetype="application/json",
                status=400,
            )
        user = User.query.filter(
            User.id == user_id,
            User.password == hashlib.sha256(password.encode("utf-8")).hexdigest(),
        ).first()
        if user:
            Transactions.query.filter(Transactions.user_id == user_id).delete()
            try:
                db.session.commit()
            except Exception as error:
                db.session.rollback()
                return Response(
                    json.dumps({"status": "ERROR", "description": error}),
                    mimetype="application/json",
                    status=500,
                )
            Categories.query.filter(Categories.user_id == user_id).delete()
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
                json.dumps({"status": "SUCCESS", "description": "DELETED"}),
                mimetype="application/json",
                status=200,
            )
        return Response(
            json.dumps({"status": "ERROR", "description": "Password is incorrect."}),
            mimetype="application/json",
            status=400,
        )
    return Response(
        json.dumps({"status": "ERROR", "description": "Check provided data format."}),
        mimetype="application/json",
        status=400,
    )


@money.route("/import/csv", methods=["POST"])
@is_authorized()
def load_from_csv():
    if "file" not in request.files:
        return Response(
            json.dumps(
                {
                    "status": "ERROR",
                    "description": "Provide file sent in form, where key=file.",
                }
            ),
            mimetype="application/json",
            status=400,
        )
    file = request.files["file"]
    if file.filename != "":
        if file and allowed_file(file.filename, app.config.get("ALLOWED_EXTENSIONS")):
            filename = uuid.uuid4().hex
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            with open(
                os.path.join(app.config["UPLOAD_FOLDER"], filename), encoding="utf-8"
            ) as csvfile:
                reader = csv.DictReader(csvfile, delimiter=";")
                required_fields = ["date", "category", "amount", "description"]
                for field in required_fields:
                    if field not in reader.fieldnames:
                        return Response(
                            json.dumps(
                                {
                                    "status": "ERROR",
                                    "description": "Error adding data from file. It seems, that file have no required columns.",
                                }
                            ),
                            mimetype="application/json",
                            status=400,
                        )
                user_id = get_current_user()
                transactions_count = 0
                for row in reader:
                    try:
                        sum = float(row["amount"])
                    except ValueError:
                        sum = 0.0

                    category = Categories.query.filter(
                        Categories.name == row["category"],
                        Categories.user_id == user_id,
                    ).first()
                    if not category:
                        category = Categories(
                            user_id=user_id, name=row["category"], income=False
                        )
                        try:
                            db.session.add(category)
                            db.session.commit()
                        except Exception as error:
                            db.session.rollback()
                            return Response(
                                json.dumps({"status": "ERROR", "description": error}),
                                mimetype="application/json",
                                status=500,
                            )
                    try:
                        date = datetime.datetime.strptime(
                            row["date"], "%d.%m.%Y"
                        ).date()
                    except ValueError:
                        date = datetime.datetime.utcnow()

                    if sum < 0:
                        sum = sum * (-1)
                    transaction = Transactions(
                        user_id=user_id,
                        category_id=category.id,
                        date_of_spent=date,
                        sum=sum,
                        comment=row["description"],
                    )
                    transactions_count += 1
                    try:
                        db.session.add(transaction)
                        db.session.commit()
                    except Exception as error:
                        db.session.rollback()
                        return Response(
                            json.dumps({"status": "ERROR", "description": error}),
                            mimetype="application/json",
                            status=500,
                        )
            os.remove(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            return Response(
                json.dumps({"status": "SUCCESS", "transactions": transactions_count}),
                mimetype="application/json",
                status=200,
            )
    return Response(
        json.dumps({"status": "ERROR", "description": "Empty file provided."}),
        mimetype="application/json",
        status=400,
    )


@money.route("/export/csv", methods=["GET"])
@is_authorized()
def export_to_csv():
    user_id = get_current_user()

    transactions = (
        Transactions.query.filter(Transactions.user_id == user_id)
        .join(Categories, Transactions.category_id == Categories.id)
        .add_columns(
            Categories.name,
            Transactions.sum,
            Transactions.date_of_spent,
            Transactions.comment,
        )
        .order_by(Transactions.date_of_spent.desc(), Transactions.id.desc())
        .all()
    )
    with io.StringIO() as csvfile:
        fieldnames = ["date", "category", "amount", "description"]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        for transaction in transactions:
            sum = transaction.sum if transaction.sum > 0.0 else (transaction.sum * (-1))
            writer.writerow(
                {
                    "date": transaction.date_of_spent.strftime("%d.%m.%Y"),
                    "category": transaction.name,
                    "amount": sum,
                    "description": transaction.comment,
                }
            )
        csvfile.seek(0)
        return Response(csvfile.read(), mimetype="text/csv", status=200)

    return Response(
        json.dumps({"status": "ERROR", "description": "Something went wrong."}),
        mimetype="application/json",
        status=500,
    )


@money.route("/categories/join", methods=["POST"])
@is_authorized()
def categories_join():
    user_id = get_current_user()

    category_from = request.args.get("category_from", None)
    try:
        category_from = int(category_from)
    except ValueError:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "category_from is not a int."}
            ),
            mimetype="application/json",
            status=400,
        )
    except TypeError:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "category_from not provided."}
            ),
            mimetype="application/json",
            status=400,
        )

    category_to = request.args.get("category_to", None)
    try:
        category_to = int(category_to)
    except ValueError:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "category_to is not a int."}
            ),
            mimetype="application/json",
            status=400,
        )
    except TypeError:
        return Response(
            json.dumps(
                {"status": "ERROR", "description": "category_to not provided."}
            ),
            mimetype="application/json",
            status=400,
        )

    transactions = (
        Transactions.query.filter(
            Transactions.user_id == user_id, Transactions.category_id == category_from
        )
        .order_by(Transactions.date_of_spent.desc(), Transactions.id.desc())
        .all()
    )
    for transaction in transactions:
        transaction.category_id = category_to
        try:
            db.session.commit()
        except Exception as error:
            db.session.rollback()
            return Response(
                json.dumps({"status": "ERROR", "description": error}),
                mimetype="application/json",
                status=500,
            )

    Categories.query.filter(
        Categories.id == category_from, Categories.user_id == user_id
    ).delete()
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
        json.dumps({"status": "SUCCESS", "description": "Categories joined."}),
        mimetype="application/json",
        status=200,
    )


@money.route("/transactions", methods=["GET", "POST", "PUT", "DELETE"])
@is_authorized()
def transactions():
    if request.method == "GET":
        user_id = get_current_user()
        start_date = request.args.get("start_date", None)
        end_date = request.args.get("end_date", None)
        category_id = request.args.get("category", None)
        try:
            category_id = int(category_id)
        except ValueError:
            category_id = None
        except TypeError:
            pass

        if category_id:
            category = Categories.query.filter(
                Categories.id == category_id, Categories.user_id == user_id
            ).first()
            if not category:
                category_id = None

        if start_date:
            try:
                start_date = datetime.datetime.strptime(start_date, "%Y-%m-%d").date()
            except ValueError:
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "Incorrect format of start_date.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )

        if end_date:
            try:
                end_date = datetime.datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError:
                return Response(
                    json.dumps(
                        {
                            "status": "ERROR",
                            "description": "Incorrect format of end_date.",
                        }
                    ),
                    mimetype="application/json",
                    status=400,
                )

        if not end_date and not start_date:
            transactions = Transactions.query.filter(
                Transactions.user_id == get_current_user()
            )
        elif end_date and not start_date:
            transactions = Transactions.query.filter(
                Transactions.user_id == get_current_user(),
                Transactions.date_of_spent <= end_date,
            )
        elif start_date and not end_date:
            transactions = Transactions.query.filter(
                Transactions.user_id == get_current_user(),
                Transactions.date_of_spent >= start_date,
            )
        elif start_date and not end_date:
            transactions = Transactions.query.filter(
                Transactions.user_id == get_current_user(),
                Transactions.date_of_spent >= start_date,
            )
        else:
            transactions = Transactions.query.filter(
                Transactions.user_id == get_current_user(),
                Transactions.date_of_spent >= start_date,
                Transactions.date_of_spent <= end_date,
            )
        if category_id:
            transactions = transactions.filter(Transactions.category_id == category_id)

        transactions = (
            transactions.join(Categories, Transactions.category_id == Categories.id)
            .add_columns(
                Transactions.id,
                Transactions.category_id,
                Transactions.date_of_spent,
                Transactions.sum,
                Transactions.comment,
                Categories.name,
                Categories.income,
            )
            .order_by(Transactions.date_of_spent.desc(), Transactions.id.desc())
            .all()
        )
        result = {"count": len(transactions), "transactions": []}
        for transaction in transactions:
            result["transactions"].append(
                {
                    "id": transaction.id,
                    "category_id": transaction.category_id,
                    "category_name": transaction.name,
                    "category_income": transaction.income,
                    "date": transaction.date_of_spent.strftime("%Y-%m-%d"),
                    "sum": transaction.sum,
                    "comment": transaction.comment,
                }
            )
        return Response(json.dumps(result), mimetype="application/json", status=200)

    elif request.method == "PUT":

        user_id = get_current_user()

        category_id = request.args.get("category", None)
        try:
            category_id = int(category_id)
        except ValueError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Category is not a int."}
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Category not provided."}
                ),
                mimetype="application/json",
                status=400,
            )
        category = Categories.query.filter(
            Categories.id == category_id, Categories.user_id == user_id
        ).first()
        if not category:
            return Response(
                json.dumps({"status": "ERROR", "description": "Category not found."}),
                mimetype="application/json",
                status=404,
            )

        date = request.args.get("date", None)
        try:
            date = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Incorrect format of date."}
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps({"status": "ERROR", "description": "Date not provided."}),
                mimetype="application/json",
                status=400,
            )

        sum = request.args.get("sum", None)
        try:
            sum = float(sum)
        except ValueError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Sum is not a int/float."}
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps({"status": "ERROR", "description": "Sum not provided."}),
                mimetype="application/json",
                status=400,
            )

        comment = request.args.get("comment", None)
        transaction = Transactions(
            user_id=user_id,
            category_id=category.id,
            date_of_spent=date,
            sum=sum,
            comment=comment,
        )
        try:
            db.session.add(transaction)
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
                {"status": "SUCCESS", "description": "ADDED", "id": transaction.id}
            ),
            mimetype="application/json",
            status=201,
        )
    elif request.method == "POST":

        user_id = get_current_user()

        transaction_id = request.args.get("transaction", None)
        try:
            transaction_id = int(transaction_id)
        except ValueError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Transaction is not a int."}
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Transaction not provided."}
                ),
                mimetype="application/json",
                status=400,
            )
        transaction = Transactions.query.filter(
            Transactions.id == transaction_id, Transactions.user_id == user_id
        ).first()
        if not transaction:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Transaction not found."}
                ),
                mimetype="application/json",
                status=404,
            )

        category_id = request.args.get("category", None)
        if category_id:
            try:
                category_id = int(category_id)
            except ValueError:
                return Response(
                    json.dumps(
                        {"status": "ERROR", "description": "Category is not a int."}
                    ),
                    mimetype="application/json",
                    status=400,
                )
            category = Categories.query.filter(
                Categories.id == category_id, Categories.user_id == user_id
            ).first()
            if not category:
                return Response(
                    json.dumps(
                        {"status": "ERROR", "description": "Category not found."}
                    ),
                    mimetype="application/json",
                    status=404,
                )
            transaction.category_id = category_id

        date = request.args.get("date", None)
        if date:
            try:
                date = datetime.datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                return Response(
                    json.dumps(
                        {"status": "ERROR", "description": "Incorrect format of date."}
                    ),
                    mimetype="application/json",
                    status=400,
                )
            transaction.date_of_spent = date

        sum = request.args.get("sum", None)
        if sum:
            try:
                sum = float(sum)
            except ValueError:
                return Response(
                    json.dumps(
                        {"status": "ERROR", "description": "Sum is not a int/float."}
                    ),
                    mimetype="application/json",
                    status=400,
                )
            transaction.sum = sum

        comment = request.args.get("comment", None)
        if comment:
            transaction.comment = str(comment)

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
                {"status": "SUCCESS", "description": "UPDATED", "id": transaction.id}
            ),
            mimetype="application/json",
            status=201,
        )
    elif request.method == "DELETE":

        user_id = get_current_user()

        transaction_id = request.args.get("transaction", None)
        try:
            transaction_id = int(transaction_id)
        except ValueError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Transaction is not a int."}
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Transaction not provided."}
                ),
                mimetype="application/json",
                status=400,
            )
        transaction = Transactions.query.filter(
            Transactions.id == transaction_id, Transactions.user_id == user_id
        ).first()
        if not transaction:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Transaction not found."}
                ),
                mimetype="application/json",
                status=404,
            )

        Transactions.query.filter(
            Transactions.id == transaction_id, Transactions.user_id == user_id
        ).delete()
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
            json.dumps({"status": "SUCCESS", "description": "DELETED"}),
            mimetype="application/json",
            status=200,
        )
    else:
        return Response(
            json.dumps({"status": "ERROR", "description": "Method not allowed."}),
            mimetype="application/json",
            status=405,
        )


@money.route("/categories", methods=["GET", "POST", "PUT", "DELETE"])
@is_authorized()
def categories():
    if request.method == "GET":
        categories = (
            Categories.query.filter(Categories.user_id == get_current_user())
            .order_by(Categories.income.desc(), Categories.id)
            .all()
        )
        result = {"count": len(categories), "categories": []}
        for category in categories:
            result["categories"].append(
                {
                    "id": category.id,
                    "name": category.name,
                    "income": category.income,
                    "description": category.description,
                }
            )
        return Response(json.dumps(result), mimetype="application/json", status=200)
    elif request.method == "PUT":

        user_id = get_current_user()
        name = request.args.get("name", None)
        if not name:
            return Response(
                json.dumps({"status": "ERROR", "description": "Name not provided."}),
                mimetype="application/json",
                status=400,
            )

        income = request.args.get("income", None)
        if not income:
            return Response(
                json.dumps({"status": "ERROR", "description": "Income not provided."}),
                mimetype="application/json",
                status=400,
            )
        income = True if income == "True" else False

        description = request.args.get("description", None)

        category = Categories(
            user_id=user_id, name=name, income=income, description=description
        )
        try:
            db.session.add(category)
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
                {"status": "SUCCESS", "description": "ADDED", "id": category.id}
            ),
            mimetype="application/json",
            status=201,
        )
    elif request.method == "POST":

        user_id = get_current_user()

        category_id = request.args.get("category", None)
        try:
            category_id = int(category_id)
        except ValueError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Category is not a int."}
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Category not provided."}
                ),
                mimetype="application/json",
                status=400,
            )

        category = Categories.query.filter(
            Categories.id == category_id, Categories.user_id == user_id
        ).first()
        if not category:
            return Response(
                json.dumps({"status": "ERROR", "description": "Category not found."}),
                mimetype="application/json",
                status=404,
            )

        name = request.args.get("name", None)
        if name:
            category.name = name

        income = request.args.get("income", None)
        if income:
            income = True if income == "True" else False
            category.income = income

        description = request.args.get("description", None)
        if description:
            category.description = str(description)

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
                {"status": "SUCCESS", "description": "UPDATED", "id": category.id}
            ),
            mimetype="application/json",
            status=201,
        )
    elif request.method == "DELETE":

        user_id = get_current_user()

        category_id = request.args.get("category", None)
        try:
            category_id = int(category_id)
        except ValueError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Category is not a int."}
                ),
                mimetype="application/json",
                status=400,
            )
        except TypeError:
            return Response(
                json.dumps(
                    {"status": "ERROR", "description": "Category not provided."}
                ),
                mimetype="application/json",
                status=400,
            )
        category = Categories.query.filter(
            Categories.id == category_id, Categories.user_id == user_id
        ).first()
        if not category:
            return Response(
                json.dumps({"status": "ERROR", "description": "Category not found."}),
                mimetype="application/json",
                status=404,
            )

        Categories.query.filter(
            Categories.id == category_id, Categories.user_id == user_id
        ).delete()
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
            json.dumps({"status": "SUCCESS", "description": "DELETED"}),
            mimetype="application/json",
            status=200,
        )
    else:
        return Response(
            json.dumps({"status": "ERROR", "description": "Method not allowed."}),
            mimetype="application/json",
            status=405,
        )


@money.route("/comments_by_categories", methods=["GET"])
@is_authorized()
def comments_by_categories():
    result = {}
    categories = (
        Categories.query.filter(Categories.user_id == get_current_user())
        .order_by(Categories.income.desc(), Categories.id)
        .all()
    )
    for category in categories:
        comments = (
            Transactions.query.filter(Transactions.category_id == category.id)
            .with_entities(Transactions.comment)
            .distinct()
            .all()
        )
        for comment in comments:
            if category.id not in result.keys():
                result[category.id] = [comment.comment]
            else:
                result[category.id].append(comment.comment)
    return Response(json.dumps(result), mimetype="application/json", status=200)
