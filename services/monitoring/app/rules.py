"""Règles de détection (pures, testables sans base)."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Detection:
    type: str
    severity: str
    message: str
    value: Optional[float] = None


def evaluate(service: dict, available: bool, cpu: Optional[float], memory: Optional[float],
             latency: Optional[int]) -> tuple[str, list[Detection]]:
    """Retourne (nouvel état du service, anomalies détectées)."""
    name = service["name"]
    if not available:
        return "down", [Detection("SERVICE_DOWN", "critical", f"{name} ne répond plus (indisponibilité détectée)")]
    found: list[Detection] = []
    if latency is not None and latency > service["latency_threshold_ms"]:
        found.append(Detection("HIGH_LATENCY", "warning",
                               f"Latence élevée sur {name} : {latency} ms (seuil {service['latency_threshold_ms']} ms)",
                               latency))
    if cpu is not None and cpu > service["cpu_threshold"]:
        sev = "critical" if cpu >= 98 else "warning"
        found.append(Detection("HIGH_CPU", sev, f"CPU à {cpu:.0f} % sur {name} (seuil {service['cpu_threshold']} %)", cpu))
    if memory is not None and memory > service["memory_threshold"]:
        found.append(Detection("HIGH_MEMORY", "warning",
                               f"Mémoire à {memory:.0f} % sur {name} (seuil {service['memory_threshold']} %)", memory))
    return ("degraded" if found else "up"), found


def incident_severity(alert_severity: str, service_type: str) -> str:
    """Correspondance alerte → sévérité incident (une base de données down est plus grave)."""
    if alert_severity == "critical":
        return "critical" if service_type in ("database", "network", "api") else "high"
    return "medium" if alert_severity == "warning" else "low"


ALL_TYPES = ("SERVICE_DOWN", "HIGH_LATENCY", "HIGH_CPU", "HIGH_MEMORY")
