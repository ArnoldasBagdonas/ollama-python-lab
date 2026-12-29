"""Authenticated, machine-scoped FastAPI service and Open Terminal schema merge."""

import hmac
import json
import os
from pathlib import Path
from typing import Annotated, Any
from urllib.request import Request as URLRequest, urlopen

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .contract import TOOLS, dispatch
from .jobs import JobStore
from .schema import JobID, Model


class Result(Model):
    job: JobID
    # Stage-specific keys and result summaries are documented in the tool descriptions.
    model_config = {"extra":"allow"}


class Created(Result):
    mode: str
    images: list[dict[str,Any]]


class Images(Result):
    images: list[dict[str,Any]]


class Preview(Result):
    image: str
    view: str
    roi: tuple[int,int,int,int]
    original_origin: tuple[int,int]


class Revision(Result):
    revision: str


class Started(Result):
    attempt: int
    active: bool


class Status(Result):
    active: bool
    attempts: int
    stop_reason: str | None
    best_attempt: int | None
    best_score: float | None
    relative_improvement: float | None
    elapsed_seconds: float
    history: list[dict[str,Any]]


class Artifacts(Result):
    attempt: dict[str,Any]
    artifacts: list[str]


class Evidence(Result):
    valid_candidate: int | None
    zip: str
    sha256: str


RESPONSES = {
    "create_job":Created,"inspect_images":Images,"crop_image":Preview,"extract_features":Preview,
    "seed_scene":Revision,"set_instances":Revision,"set_observations":Revision,
    "define_geometry":Revision,"define_draft":Revision,"define_seating_frame":Revision,"fit_geometry":Started,
    "build_cad":Artifacts,"render_comparison":Artifacts,"validate":Artifacts,
    "job_status":Status,"cancel_job":Status,"export":Evidence,
}


def app_for(workspace, state, key_path, terminal=None):
    app = FastAPI(title="3d_from_views",version="1.0",docs_url=None,redoc_url=None,openapi_url=None)

    def verify(authorization: Annotated[str | None,Header()] = None):
        try:
            secret = Path(key_path).read_text().strip()
        except OSError:
            raise HTTPException(503,"Machine provisioning is pending") from None
        if not secret or not hmac.compare_digest((authorization or "").encode(),f"Bearer {secret}".encode()):
            raise HTTPException(401,"Invalid machine key")
        return secret

    def owner(_: Annotated[str,Depends(verify)], x_user_id: Annotated[str | None,Header()] = None):
        if not x_user_id or len(x_user_id)>128:
            raise HTTPException(400,"Missing verified machine user ID")
        return x_user_id

    # Keep server-side validation failures compact and avoid echoing untrusted input.
    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError):
        return JSONResponse(status_code=422,content={"detail": [
            {"loc": list(e["loc"]), "msg": e["msg"]} for e in error.errors()[:12]
        ]})

    def add(name, schema, purpose):
        def endpoint(body, principal=Depends(owner)):
            store = JobStore(state,workspace,principal,public=True)
            try:
                payload = dispatch(store,name,body)
                return payload
            except FileNotFoundError as e:
                raise HTTPException(404,str(e)) from None
            except (ValueError,OSError) as e:
                raise HTTPException(422,str(e)[:600]) from None
            except RuntimeError as e:
                raise HTTPException(409,str(e)[:600]) from None

        endpoint.__annotations__["body"] = schema
        app.add_api_route(f"/views3d/{name}",endpoint,methods=["POST"],operation_id="views3d_"+name,
                          response_model=RESPONSES.get(name,Result),summary=purpose,
                          responses={401:{"description":"Machine authentication required"},
                                     404:{"description":"Job absent or inaccessible"},
                                     409:{"description":"State or capacity conflict"},
                                     422:{"description":"Input or workflow validation failed"}})

    for name,(schema,purpose) in TOOLS.items():
        add(name,schema,purpose)

    @app.get("/openapi.json",include_in_schema=False)
    def discovery(secret=Depends(verify)):
        framework = app.openapi()
        if not terminal:
            return framework
        try:
            req = URLRequest(terminal+"/terminal-openapi.json",headers={"Authorization":"Bearer "+secret})
            with urlopen(req,timeout=8) as response:
                base = json.load(response)
        except (OSError,ValueError):
            raise HTTPException(502,"Terminal schema unavailable") from None
        # Avoid collisions between Open Terminal and FastAPI's same-named validation classes.
        renamed = {name:"Views3d_"+name for name in framework.get("components",{}).get("schemas",{})}
        def rewrite(value):
            if isinstance(value,dict):
                return {key: ("#/components/schemas/"+renamed[item.rsplit("/",1)[1]]
                              if isinstance(item,str) and item.startswith("#/components/schemas/") else
                              rewrite(item)) for key,item in value.items()}
            if isinstance(value,list):
                return [rewrite(item) for item in value]
            return value
        definitions = framework.get("components",{}).get("schemas",{})
        base.setdefault("components",{}).setdefault("schemas",{}).update(
            {renamed[name]:rewrite(definition) for name,definition in definitions.items()})
        base["paths"].update(rewrite(framework["paths"]))
        return base

    return app


def create_app():
    return app_for(os.environ.get("VIEWS3D_WORKSPACE","/sandbox"),
                   os.environ.get("VIEWS3D_STATE","/state"),
                   os.environ.get("VIEWS3D_MACHINE_KEY","/run/views3d/key"),
                   os.environ.get("VIEWS3D_TERMINAL"))
