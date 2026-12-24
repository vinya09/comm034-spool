import azure.functions as func
from studio import app_for, make_store
from shelf import transfer

storage = make_store()
wsgi = func.WsgiMiddleware(app_for(storage).wsgi_app)
app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)


@app.route(route="{*path}", methods=["GET", "POST"])
def broadcast(req: func.HttpRequest, context: func.Context) -> func.HttpResponse:
    return wsgi.handle(req, context)


@app.timer_trigger(schedule="%SPOOL_CLOCK%", arg_name="clock", use_monitor=True)
def export_scripts(clock: func.TimerRequest):
    transfer(storage, "Azure timer")
