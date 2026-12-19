"""Import all models so Alembic autogenerate and relationships see them."""
from app.models.base import Base  # noqa: F401
from app.models.identity import LoginAttempt, Permission, Role, RolePermission, User, UserRole, UserSession  # noqa: F401
from app.models.organization import Department, ReferenceData  # noqa: F401
from app.models.system import AuditLog, Notification, SystemSetting  # noqa: F401
from app.models.scenario import (  # noqa: F401
    Attachment, ReferenceCounter, Scenario, ScenarioAdministrative, ScenarioCourse, ScenarioDesign, ScenarioDevice,
    ScenarioFile,
    ScenarioImpactRecord, ScenarioObjective, ScenarioResults, ScenarioScene, ScenarioSkill, ScenarioTechnical,
    ScenarioTraining, ScenarioUsageProfile, ScenarioUsageRecord,
)
from app.models.workflow import (  # noqa: F401
    Approval, Assignment, AssignmentSection, ReviewComment, ScenarioFieldFlag, SectionVerification, WorkflowHistory,
)
from app.models.evaluation import (  # noqa: F401
    ChangeRequestHistory, EvaluationCriteriaSet, EvaluationCriterion, EvaluationCriterionVersion, EvaluationScore,
    ImprovementOpportunity,
    ScenarioEvaluation, ScenarioGap, ScenarioRecommendation,
)
from app.models.insights import (  # noqa: F401
    DashboardSetting, DemoDashboardSetting, ImportBatch, KpiDefinition, KpiRecord,
)
from app.models.lifecycle import ScenarioRequest, ScenarioStageHistory  # noqa: F401
from app.models.development import (  # noqa: F401
    ScenarioHandover, ScenarioMeeting, ScenarioPlan, ScenarioPlanPhase, ScenarioVersion,
)
from app.models.srs import SrsDocument, SrsScene, SrsSection  # noqa: F401
from app.models.tna import TnaDocument, TnaSection  # noqa: F401
