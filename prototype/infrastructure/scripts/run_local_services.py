"""Start domain services on the ports from peoplepulse_common.settings."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = [
    ROOT / "packages" / name
    for name in ("common", "database", "authentication", "authorization", "observability", "messaging", "api-contracts", "ai-common", "agent-sdk")
]

SERVICES = [
    ("identity-service", 8001),
    ("organization-service", 8002),
    ("employee-service", 8003),
    ("attendance-service", 8004),
    ("leave-service", 8005),
    ("skills-service", 8006),
    ("recruitment-service", 8007),
    ("interview-service", 8008),
    ("onboarding-service", 8009),
    ("client-project-service", 8010),
    ("resource-management-service", 8011),
    ("ai-orchestration-service", 8012),
    ("knowledge-service", 8013),
    ("notification-service", 8014),
    ("audit-service", 8015),
    ("api-gateway", 8080),
]


def listening(port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(str(path) for path in PACKAGES)
    env.setdefault("DATABASE_URL", "postgresql://peoplepulse:change-me-db@localhost:5432/peoplepulse")
    env.setdefault("REDIS_URL", "redis://localhost:6379/0")
    env.setdefault("JWT_SECRET", "change-me-jwt-secret-use-a-long-random-string")
    env.setdefault("ADMIN_EMAIL", "admin@peoplepulse.local")
    env.setdefault("ADMIN_PASSWORD", "ChangeMeNow!123")
    env.setdefault("LLM_PROVIDER", "mock")
    env.setdefault("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080")
    names = {
        "IDENTITY_URL": "http://localhost:8001",
        "ORGANIZATION_URL": "http://localhost:8002",
        "EMPLOYEE_URL": "http://localhost:8003",
        "ATTENDANCE_URL": "http://localhost:8004",
        "LEAVE_URL": "http://localhost:8005",
        "SKILLS_URL": "http://localhost:8006",
        "RECRUITMENT_URL": "http://localhost:8007",
        "INTERVIEW_URL": "http://localhost:8008",
        "ONBOARDING_URL": "http://localhost:8009",
        "CLIENT_PROJECT_URL": "http://localhost:8010",
        "RESOURCE_URL": "http://localhost:8011",
        "AI_URL": "http://localhost:8012",
        "KNOWLEDGE_URL": "http://localhost:8013",
        "NOTIFICATION_URL": "http://localhost:8014",
        "AUDIT_URL": "http://localhost:8015",
        "GATEWAY_PUBLIC_URL": "http://localhost:8080",
    }
    env.update(names)
    log_dir = ROOT / "infrastructure" / "scripts" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    for name, port in SERVICES:
        if listening(port):
            print(f"skip {name} :{port} already listening")
            continue
        log = open(log_dir / f"{name}.log", "w", encoding="utf-8")
        child_env = env.copy()
        child_env["PORT"] = str(port)
        child_env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "services" / name), env["PYTHONPATH"]])
        subprocess.Popen(
            [sys.executable, "-m", "app.main"],
            cwd=ROOT / "services" / name,
            env=child_env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        print(f"start {name} :{port}")


if __name__ == "__main__":
    main()
