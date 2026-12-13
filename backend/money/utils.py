from flask import request
from backend.money.models import Transactions, Categories
from backend.extensions import db
import datetime

def allowed_file(filename, allowed):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed