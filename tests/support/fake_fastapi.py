"""TEST INFRASTRUCTURE ONLY. fastapi/pydantic could not be installed in the build sandbox (no network), so this
module stands in for them: it records the routes an app declares so the REAL handler functions in
backend-zakera/app.py and tts-service/app.py can be called directly or served by http_shim.py.
It proves handler logic, NOT real FastAPI/Starlette/uvicorn behaviour."""
import sys
import types


class ValidationError(Exception):
    pass


class FieldInfo:
    def __init__(self, default=..., **kw):
        self.default, self.kw = default, kw


def Field(default=..., **kw):
    return FieldInfo(default, **kw)


class BaseModel:
    def __init__(self, **data):
        for name in getattr(type(self), "__annotations__", {}):
            dflt = getattr(type(self), name, ...)
            kw = {}
            if isinstance(dflt, FieldInfo):
                dflt, kw = dflt.default, dflt.kw
            if name in data:
                v = data[name]
            elif dflt is ...:
                raise ValidationError(f"{name} is required")
            else:
                v = dflt
            if isinstance(v, str) and len(v) < kw.get("min_length", 0):
                raise ValidationError(f"{name} too short")
            if isinstance(v, str) and len(v) > kw.get("max_length", 10**9):
                raise ValidationError(f"{name} too long")
            setattr(self, name, v)


class HTTPException(Exception):
    def __init__(self, status_code, detail=None):
        self.status_code, self.detail = status_code, detail


class HeaderInfo:
    def __init__(self, default=None):
        self.default = default


def Header(default=None, **kw):
    return HeaderInfo(default)


class Response:
    def __init__(self, content=b"", media_type=None, headers=None, status_code=200):
        self.content, self.media_type, self.headers, self.status_code = content, media_type, headers or {}, status_code


class Request:  # test double: only used as a type hint by exception handlers
    pass


class RequestValidationError(Exception):
    pass


class JSONResponse(Response):
    def __init__(self, status_code=200, content=None, headers=None):
        import json
        super().__init__(json.dumps(content, ensure_ascii=False).encode(), "application/json", headers, status_code)


async def http_exception_handler(request, exc):
    return JSONResponse(exc.status_code, {"detail": exc.detail})


class CORSMiddleware:  # marker; the kwargs given to add_middleware are what we inspect
    pass


class FastAPI:
    def __init__(self, **kw):
        self.routes, self.middleware, self.startup_handlers = [], [], []

    def add_middleware(self, cls, **kw):
        self.middleware.append((cls, kw))

    def _route(self, method):
        def deco_factory(path, **kw):
            def deco(fn):
                self.routes.append((method, path, fn))
                return fn
            return deco
        return deco_factory

    get = property(lambda self: self._route("GET"))
    post = property(lambda self: self._route("POST"))

    def exception_handler(self, exc_cls):
        def deco(fn):
            return fn
        return deco

    def on_event(self, name):
        def deco(fn):
            self.startup_handlers.append(fn)
            return fn
        return deco


def install():
    def mod(name, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        sys.modules[name] = m
        return m
    mod("pydantic", BaseModel=BaseModel, Field=Field)
    mod("fastapi", FastAPI=FastAPI, Header=Header, HTTPException=HTTPException, Request=Request)
    mod("fastapi.exception_handlers", http_exception_handler=http_exception_handler)
    mod("fastapi.exceptions", RequestValidationError=RequestValidationError)
    mod("starlette")
    mod("starlette.exceptions", HTTPException=HTTPException)
    mod("fastapi.middleware")
    mod("fastapi.middleware.cors", CORSMiddleware=CORSMiddleware)
    mod("fastapi.responses", Response=Response, JSONResponse=JSONResponse)
