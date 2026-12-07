from pathlib import Path
from releases.reports import _rows
from releases.services import MANAGERS, ReleaseProject
from releases.services import WorkflowError
from qa.models import Question
from django.db.models import Avg, Count


def playtest_analysis(user,organization_id,project_id):
    ReleaseProject(user,organization_id,project_id).authorize(MANAGERS)
    root = Path(__file__).parent/"sql"
    return {name:_rows(root/f"aq04_{name}.sql",project_id,organization_id)
            for name in ("bugs","sessions","questions")}


def compare_ratings(user, organization_id, project_id, left, right, device):
    """Conservative comparison for an explicitly chosen pair of prompts and device."""
    ReleaseProject(user, organization_id, project_id).authorize(MANAGERS)
    questions = list(Question.objects.select_related("session__build").filter(
        pk__in=(left,right), session__build__project_id=project_id, organization_id=organization_id, kind="rating"))
    if len(questions)!=2 or not device.strip():
        raise WorkflowError("İki ayrı yetkili puan sorusu ve cihaz koşulu gerekir.")
    def conditions(q):
        return (q.prompt.strip(), q.required, q.session.objective.strip(), q.session.instructions.strip(), q.session.build.platform)
    a,b = questions
    if conditions(a)!=conditions(b) or a.session.build_id==b.session.build_id:
        raise WorkflowError("Karşılaştırma için soru, yönerge, amaç ve platform eşleşmelidir.")
    from qa.models import Response
    return [dict(build_id=q.session.build_id, **Response.objects.filter(question=q,participant__device_text=device)
                 .aggregate(sample=Count("rating_value"),average=Avg("rating_value"))) for q in questions]
