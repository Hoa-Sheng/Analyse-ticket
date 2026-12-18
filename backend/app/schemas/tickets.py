from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import IssueKind, Known, Missing, Step
from app.schemas.emails import EmailShort


class ClientRef(BaseModel):
    id: int
    name: str


class NextAction(BaseModel):
    kind: str
    label: str


class TicketResume(BaseModel):
    id: int
    reference: str
    client: ClientRef
    city: str | None
    subject: str
    step: Step
    source_status: str | None
    date: Known[str]
    amount_ht: Known[float]
    tva_pct: Known[float]
    overdue_days: int | None
    issues: list[IssueKind]
    next_action: NextAction
    version: int


class TicketPage(BaseModel):
    items: list[TicketResume]
    total: int
    page: int
    page_size: int


class Chantier(BaseModel):
    age_logement_ans: Known[int]
    local_professionnel: Known[bool]
    agencement_mobilier_pur: Known[bool]
    depose_integrale: Known[bool]
    etage_sans_ascenseur: Known[bool]
    hyper_centre_abf: Known[bool]


class Line(BaseModel):
    rank: int
    label: str
    quantity: float | None
    amount_ht: float | None
    product_ref: str | None
    mapping_status: Literal["valide", "a_valider", "aucun"]


class Tva(BaseModel):
    rate_pct: Known[float]
    rule_code: str | None
    mention: str | None
    sources: list[str]
    origin: Literal["calcul", "fichier"]


class HistoryItem(BaseModel):
    at: str
    actor: Literal["bruno", "serveur", "assistant"]
    kind: str
    text: str
    email_id: int | None


class TicketDetail(TicketResume):
    chantier: Chantier
    lines: list[Line]
    tva: Tva
    missing_info: list[Missing]
    history: list[HistoryItem]
    emails: list[EmailShort]
    allowed_steps: list[Step]


class ChantierPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    age_logement_ans: int | None = Field(None, ge=0, le=500)
    local_professionnel: bool | None = None
    agencement_mobilier_pur: bool | None = None
    depose_integrale: bool | None = None
    etage_sans_ascenseur: bool | None = None
    hyper_centre_abf: bool | None = None


class TicketPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    step: Step | None = None
    chantier: ChantierPatch | None = None
    note: str | None = Field(None, min_length=1, max_length=2000)
    amount_ht: float | None = Field(
        None, strict=True, ge=0.01, le=10_000_000, allow_inf_nan=False
    )


class DashboardTodo(BaseModel):
    kind: Literal[
        "email_a_valider", "devis_a_faire", "info_manquante", "relance_en_retard"
    ]
    ticket_id: int
    email_id: int | None
    title: str
    detail: str
    since_days: int | None
    action_label: str


class DashboardFigure(BaseModel):
    key: Literal["devis_en_cours", "taux_signature", "montant_en_attente"]
    label: str
    value: Known[float]
    unit: Literal["devis", "pct", "eur"]
    note: str | None
    filter: dict


class StepCount(BaseModel):
    step: Step
    count: int
    filter: dict


class DashboardMonth(BaseModel):
    month: str
    signed: float
    awaiting: float


class DashboardRevenue(BaseModel):
    items: list[DashboardMonth]
    note: str | None


class UpcomingJob(BaseModel):
    week: int
    day: str
    team: str
    client: str
    place: str
    work: str
    planned_hours: float


class UpcomingJobs(BaseModel):
    items: list[UpcomingJob]
    empty_reason: str | None


class DataIssue(BaseModel):
    kind: IssueKind
    label: str
    count: int
    filter: dict


class Dashboard(BaseModel):
    todo: list[DashboardTodo]
    figures: list[DashboardFigure]
    steps: list[StepCount]
    revenue_by_month: DashboardRevenue
    upcoming_jobs: UpcomingJobs
    data_issues: list[DataIssue]


class Meta(BaseModel):
    data_mode: str
    email_mode: str
    today: str
