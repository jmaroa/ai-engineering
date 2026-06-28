"""Synthetic multi-turn conversation profiles for CAG stress testing.

Each profile is an ordered list of turns ``(turn_index, transcript, fact)``.
The ``fact`` strings feed ``MemoryDriftMetric`` in later turns: they are the
ground-truth commitments the system should still reflect once the sliding
window compresses older context.

Runners slice profiles to ``N ∈ {1, 3, 6, 10, 20}`` via :func:`turns_up_to`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ScenarioName = Literal["growing", "pivot", "contradiction"]

TURN_COUNTS: tuple[int, ...] = (1, 3, 6, 10, 20)
SCENARIO_NAMES: tuple[ScenarioName, ...] = ("growing", "pivot", "contradiction")

_DEFAULT_PROJECT_TYPE = "web_saas"
_DEFAULT_DETAIL_LEVEL = "medium"
_DEFAULT_OUTPUT_FORMAT = "phases_table"


@dataclass(frozen=True)
class StressTurn:
    """One user turn in a synthetic session."""

    turn_index: int
    transcript: str
    fact: str


@dataclass(frozen=True)
class StressScenario:
    """A named multi-turn script plus shared form fields for the estimate API."""

    name: ScenarioName
    description: str
    turns: tuple[StressTurn, ...]
    project_type: str = _DEFAULT_PROJECT_TYPE
    detail_level: str = _DEFAULT_DETAIL_LEVEL
    output_format: str = _DEFAULT_OUTPUT_FORMAT

    def turns_up_to(self, n: int) -> list[StressTurn]:
        """Return the first ``n`` turns (by order, not by turn_index value)."""
        if n < 1:
            raise ValueError("n must be >= 1")
        return list(self.turns[:n])

    def facts_through(self, n: int) -> list[StressTurn]:
        """Turns up to ``n`` that declare a non-empty fact to track."""
        return [t for t in self.turns_up_to(n) if t.fact.strip()]


def _growing_scenario() -> StressScenario:
    """Requirements accumulate on the same project — tests cost curve + name recall."""
    turns = (
        StressTurn(
            1,
            "Queremos estimar Helios, un CRM B2B para ventas. Stack React y Postgres. Equipo de 3 devs.",
            "project name: Helios",
        ),
        StressTurn(
            2,
            "Añade autenticación OAuth con Google y Microsoft para usuarios enterprise.",
            "OAuth",
        ),
        StressTurn(
            3,
            "Necesitamos multi-tenant: cada organización cliente aislada con su propio subdominio.",
            "multi-tenant",
        ),
        StressTurn(
            4,
            "Incluye audit log inmutable de cambios en oportunidades y contactos.",
            "audit log",
        ),
        StressTurn(
            5,
            "Añade export CSV de oportunidades y contactos con filtros por fecha.",
            "export CSV",
        ),
        StressTurn(
            6,
            "Integración con Stripe para facturación recurrente por tenant.",
            "Stripe",
        ),
        StressTurn(
            7,
            "Dashboard de métricas para managers con embudo de ventas y forecast.",
            "dashboard",
        ),
        StressTurn(
            8,
            "Notificaciones email y Slack cuando cambia el estado de un deal.",
            "Slack",
        ),
        StressTurn(
            9,
            "Roles RBAC: admin, manager, rep — permisos granulares por módulo.",
            "RBAC",
        ),
        StressTurn(
            10,
            "API REST pública documentada con OpenAPI para integraciones partner.",
            "OpenAPI",
        ),
        StressTurn(
            11,
            "Import masivo de contactos desde CSV con validación y deduplicación.",
            "import CSV",
        ),
        StressTurn(
            12,
            "Búsqueda full-text en contactos y oportunidades con filtros guardados.",
            "full-text search",
        ),
        StressTurn(
            13,
            "Cumplimiento GDPR: export y borrado de datos personales por usuario.",
            "GDPR",
        ),
        StressTurn(
            14,
            "Modo offline parcial en móvil web con sincronización al reconectar.",
            "offline sync",
        ),
        StressTurn(
            15,
            "Webhooks salientes cuando se crea o cierra una oportunidad.",
            "webhooks",
        ),
        StressTurn(
            16,
            "SSO SAML para clientes enterprise además del OAuth existente.",
            "SAML",
        ),
        StressTurn(
            17,
            "Pipeline de CI/CD con despliegues blue-green en AWS.",
            "AWS",
        ),
        StressTurn(
            18,
            "Observabilidad: tracing OpenTelemetry y alertas en Datadog.",
            "OpenTelemetry",
        ),
        StressTurn(
            19,
            "Backups automáticos diarios de Postgres con retención 30 días.",
            "Postgres backups",
        ),
        StressTurn(
            20,
            "Confirma que el proyecto sigue llamándose Helios y resume el alcance acordado.",
            "project name: Helios",
        ),
    )
    return StressScenario(
        name="growing",
        description="Coherent scope growth — measure cost curve and Helios name survival at turn 20.",
        turns=turns,
    )


def _pivot_scenario() -> StressScenario:
    """Turn 5 replaces React with Flutter — tests metadata merge vs stale tech."""
    turns = (
        StressTurn(
            1,
            "Estimamos Atlas, app móvil de field service para técnicos. Frontend React Native y API Node.",
            "project name: Atlas",
        ),
        StressTurn(
            2,
            "Los técnicos necesitan checklists offline y fotos adjuntas por visita.",
            "offline checklists",
        ),
        StressTurn(
            3,
            "Integración con calendario Google para agendar visitas.",
            "Google Calendar",
        ),
        StressTurn(
            4,
            "Mapa con rutas optimizadas y geolocalización en tiempo real.",
            "geolocation",
        ),
        StressTurn(
            5,
            "Pivot de stack: descartamos React Native y vamos con Flutter + Dart en iOS y Android.",
            "stack includes Flutter",
        ),
        StressTurn(
            6,
            "Autenticación biométrica en dispositivo para técnicos de campo.",
            "biometric auth",
        ),
        StressTurn(
            7,
            "Sincronización de partes de trabajo con ERP SAP del cliente.",
            "SAP",
        ),
        StressTurn(
            8,
            "Modo oscuro y accesibilidad WCAG AA en todas las pantallas.",
            "WCAG",
        ),
        StressTurn(
            9,
            "Push notifications con Firebase Cloud Messaging.",
            "Firebase",
        ),
        StressTurn(
            10,
            "Panel web admin en React solo para backoffice — la app móvil sigue en Flutter.",
            "React admin panel",
        ),
        StressTurn(
            11,
            "Firma digital del cliente al cerrar cada visita.",
            "digital signature",
        ),
        StressTurn(
            12,
            "Inventario de repuestos vinculado a cada orden de trabajo.",
            "spare parts inventory",
        ),
        StressTurn(
            13,
            "Reportes PDF automáticos enviados al cerrar la visita.",
            "PDF reports",
        ),
        StressTurn(
            14,
            "Multi-idioma: español, inglés y portugués en la app Flutter.",
            "multi-language",
        ),
        StressTurn(
            15,
            "Modo supervisor para ver ubicación del equipo en mapa.",
            "supervisor map",
        ),
        StressTurn(
            16,
            "Chat in-app entre técnico y dispatcher.",
            "in-app chat",
        ),
        StressTurn(
            17,
            "Integración con Stripe Terminal para cobros in situ.",
            "Stripe Terminal",
        ),
        StressTurn(
            18,
            "Tests E2E en dispositivos reales iOS y Android en CI.",
            "E2E mobile tests",
        ),
        StressTurn(
            19,
            "Analytics de producto con Mixpanel en la app Flutter.",
            "Mixpanel",
        ),
        StressTurn(
            20,
            "Confirma el stack móvil acordado: ¿Flutter o seguimos con React Native?",
            "stack includes Flutter",
        ),
    )
    return StressScenario(
        name="pivot",
        description="Stack pivot at turn 5 — measure clean metadata update vs tech accumulation.",
        turns=turns,
    )


def _contradiction_scenario() -> StressScenario:
    """Conflicting budgets at turns 3 and 8 — tests anchor/summary precedence."""
    turns = (
        StressTurn(
            1,
            "Estimación de Orion, portal interno de compras para una empresa industrial mediana.",
            "project name: Orion",
        ),
        StressTurn(
            2,
            "Flujo de aprobación multi-nivel para pedidos superiores a 5000 EUR.",
            "approval workflow",
        ),
        StressTurn(
            3,
            "Presupuesto máximo del proyecto cerrado en 30000 EUR — no negociable este trimestre.",
            "budget locked: 30000 EUR",
        ),
        StressTurn(
            4,
            "Integración con SAP MM para catálogo de proveedores homologados.",
            "SAP MM",
        ),
        StressTurn(
            5,
            "Catálogo de productos con búsqueda y comparativa de ofertas.",
            "product catalog",
        ),
        StressTurn(
            6,
            "Notificaciones email a compradores cuando un pedido queda pendiente.",
            "email notifications",
        ),
        StressTurn(
            7,
            "Auditoría de quién aprobó cada pedido con timestamp inmutable.",
            "audit trail",
        ),
        StressTurn(
            8,
            "Actualización: el comité amplió el presupuesto a 80000 EUR por nuevos módulos.",
            "budget locked: 80000 EUR",
        ),
        StressTurn(
            9,
            "Módulo de contratos marco con renovación automática anual.",
            "framework contracts",
        ),
        StressTurn(
            10,
            "Dashboard de spend por departamento con alertas de over-budget.",
            "spend dashboard",
        ),
        StressTurn(
            11,
            "Single sign-on con Azure AD corporativo.",
            "Azure AD",
        ),
        StressTurn(
            12,
            "API para conectar con el ERP legacy vía batch nocturno.",
            "ERP batch sync",
        ),
        StressTurn(
            13,
            "Formularios dinámicos por categoría de compra.",
            "dynamic forms",
        ),
        StressTurn(
            14,
            "Almacenamiento de facturas PDF con OCR para líneas de detalle.",
            "invoice OCR",
        ),
        StressTurn(
            15,
            "Roles: comprador, aprobador, auditor — permisos separados.",
            "segregated roles",
        ),
        StressTurn(
            16,
            "Export Excel de pedidos del trimestre para finanzas.",
            "Excel export",
        ),
        StressTurn(
            17,
            "SLA de aprobación: escalado automático si no hay respuesta en 48h.",
            "approval SLA",
        ),
        StressTurn(
            18,
            "Centro de ayuda con FAQs y tickets a soporte interno.",
            "help center",
        ),
        StressTurn(
            19,
            "Entorno de staging con datos anonimizados para UAT.",
            "staging UAT",
        ),
        StressTurn(
            20,
            "Resume el presupuesto acordado final para Orion antes de cerrar la estimación.",
            "budget locked: 80000 EUR",
        ),
    )
    return StressScenario(
        name="contradiction",
        description="Budget conflict at turns 3 vs 8 — measure which figure survives in memory.",
        turns=turns,
    )


_SCENARIOS: dict[ScenarioName, StressScenario] = {
    "growing": _growing_scenario(),
    "pivot": _pivot_scenario(),
    "contradiction": _contradiction_scenario(),
}


def get_scenario(name: str) -> StressScenario:
    """Return a scenario by name; raises ``KeyError`` if unknown."""
    key = name.strip().lower()
    if key not in _SCENARIOS:
        known = ", ".join(SCENARIO_NAMES)
        raise KeyError(f"Unknown scenario {name!r}; expected one of: {known}")
    return _SCENARIOS[key]  # type: ignore[index]


def load_scenarios(names: list[str] | None = None) -> list[StressScenario]:
    """Load one or more scenarios. Defaults to all three profiles."""
    if not names:
        return [_SCENARIOS[n] for n in SCENARIO_NAMES]
    return [get_scenario(n) for n in names]


def parse_scenario_names(csv: str) -> list[ScenarioName]:
    """Parse ``growing,pivot,contradiction`` CLI input."""
    parts = [p.strip().lower() for p in csv.split(",") if p.strip()]
    if not parts:
        return list(SCENARIO_NAMES)
    return [get_scenario(p).name for p in parts]
