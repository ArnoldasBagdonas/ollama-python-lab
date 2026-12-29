"""GPU catalog presets and benchmark execution budgets."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSettings:
    context: int | None
    max_context: int | None
    request_timeout_seconds: int
    run_timeout_seconds: int


def bounded_seconds(value, key, *, minimum=1):
    if type(value) is not int or not minimum <= value <= 7200:
        raise ValueError(f"{key} must be an integer between {minimum} and 7200 seconds")
    return value


def model_settings(catalog, tag):
    defaults = catalog.get("execution_defaults",{})
    settings = catalog.get("model_settings")
    if not isinstance(defaults,dict) or ("model_settings" in catalog and not isinstance(settings,dict)):
        raise ValueError("execution_defaults and model_settings must be JSON objects")
    if settings is not None and any(key in catalog for key in ("context","max_context")):
        raise ValueError("Use model_settings or the legacy context tables")
    if settings is None:
        record = {"context":catalog.get("context",{}).get(tag),"max_context":catalog.get("max_context",{}).get(tag)}
    else:
        record = settings.get(tag,{})
    if not isinstance(record,dict):
        raise ValueError(f"Configure {tag} as a model settings object")
    context = record.get("context")
    maximum = record.get("max_context")
    if not all(v is None or (type(v) is int and v>0) for v in (context,maximum)):
        raise ValueError(f"Invalid context or max_context for {tag}")
    if context is not None and (maximum is None or context>maximum):
        raise ValueError(f"Context for {tag} exceeds its configured max_context or has no maximum")
    requested = record.get("request_timeout_seconds",defaults.get("request_timeout_seconds",300))
    runtime = record.get("run_timeout_seconds",defaults.get("run_timeout_seconds",3600))
    return ModelSettings(context,maximum,bounded_seconds(requested,"request_timeout_seconds"),
                         bounded_seconds(runtime,"run_timeout_seconds",minimum=10))
