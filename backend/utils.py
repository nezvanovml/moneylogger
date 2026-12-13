import datetime
from flask import request, current_app as app


def getClientIP(req):
    if req.headers.get('X-Real-IP'):
        return req.headers.get('X-Real-IP')
    elif req.headers.get('X-Forwarded-For'):
        return req.headers.get('X-Forwarded-For')
    else:
        return req.headers.get('REMOTE_ADDR')


# returns datetime if ISO 8601 format
def format_datetime(date, timezone=None):
    if not timezone:
        return date.strftime("%Y-%m-%dT%H:%M:%SZ")

    if timezone > 0:
        date = date + datetime.timedelta(hours=timezone)
        return date.strftime(f"%Y-%m-%dT%H:%M:%S+{str(timezone).zfill(2)}:00")
    elif timezone < 0:
        date = date - datetime.timedelta(hours=abs(timezone))
        return date.strftime(f"%Y-%m-%dT%H:%M:%S-{str(timezone).zfill(2)}:00")


# returns datetime if ISO 8601 format
def format_date(date, timezone=None):
    if not timezone:
        return date.strftime("%Y-%m-%d")

    if timezone > 0:
        date = date + datetime.timedelta(hours=timezone)
        return date.strftime(f"%Y-%m-%d")
    elif timezone < 0:
        date = date - datetime.timedelta(hours=abs(timezone))
        return date.strftime(f"%Y-%m-%d")

def parse_date(date, timezone=None):
    try:
        date = datetime.datetime.strptime(date, '%Y-%m-%d')
    except Exception:
        return None
    if not timezone:
        return date
    if timezone > 0:
        return (date - datetime.timedelta(hours=timezone))
    elif timezone < 0:
        return (date + datetime.timedelta(hours=abs(timezone)))
