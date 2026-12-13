from flask import current_app, request, Response
import json


# remove this code after test
@current_app.after_request
def af_req(response):
    response.headers.set("Access-Control-Allow-Origin", "*")
    response.headers.set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE")
    response.headers.set(
        "Access-Control-Allow-Headers",
        "Origin, X-Requested-With, Content-Type, Accept, Authorization",
    )
    return response


# remove this code after test


@current_app.errorhandler(405)
def error_405(e):
    return Response(
        json.dumps({"error": "Method not allowed."}),
        mimetype="application/json",
        status=405,
    )


@current_app.errorhandler(404)
def error_404(e):
    return Response(
        json.dumps({"error": "Not found."}), mimetype="application/json", status=404
    )


@current_app.errorhandler(500)
def error_handler(e):
    # Send email to all ADMINS.
    exception_name = e.__class__.__name__
    view_module = request.endpoint
    print("{} exception in {}".format(exception_name, view_module))
    return Response(
        json.dumps({"error": "Something goes wrong. We are working on it already."}),
        mimetype="application/json",
        status=500,
    )
