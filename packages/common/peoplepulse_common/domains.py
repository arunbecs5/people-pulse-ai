from __future__ import annotations

import os
import sys
import types
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

DOMAIN_SERVICES = {
    "identity": "identity-service",
    "organization": "organization-service",
    "notification": "notification-service",
    "audit": "audit-service",
    "employee": "employee-service",
    "attendance": "attendance-service",
    "leave": "leave-service",
    "skills": "skills-service",
    "recruitment": "recruitment-service",
    "interview": "interview-service",
    "onboarding": "onboarding-service",
    "client": "client-project-service",
    "resource": "resource-management-service",
    "ai": "ai-orchestration-service",
    "knowledge": "knowledge-service",
}


def domain_dir(name: str) -> Path:
    root = os.getenv("DOMAINS_ROOT")
    if root:
        return Path(root) / name
    repo = Path(__file__).resolve().parents[3]
    return repo / "services" / DOMAIN_SERVICES[name] / "app"


def load_module(alias: str, path: Path):
    spec = spec_from_file_location(alias, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    module = module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


def load_router(name: str):
    return load_module(f"peoplepulse_domain_{name}_routes", domain_dir(name) / "routes.py").router


def install_app_package(app_dir: Path) -> None:
    pkg = types.ModuleType("app")
    pkg.__path__ = [str(app_dir)]
    sys.modules["app"] = pkg
