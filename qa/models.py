from django.db import models

from common.models import OrganizationScopedModel


class TestSession(OrganizationScopedModel):
    build = models.ForeignKey("releases.Build", on_delete=models.PROTECT, related_name="+")
    name = models.CharField(max_length=255)
    objective = models.TextField()
    instructions = models.TextField()
    opens_at = models.DateTimeField()
    closes_at = models.DateTimeField()
    status = models.CharField(max_length=24, default="draft")

    class Meta:
        db_table = "test_sessions"


class TestParticipant(OrganizationScopedModel):
    session = models.ForeignKey("TestSession", on_delete=models.PROTECT, related_name="+")
    contact = models.ForeignKey("core.Contact", on_delete=models.PROTECT, related_name="+")
    tester_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    device_text = models.TextField(blank=True, default="")
    played_minutes = models.PositiveIntegerField(blank=True, null=True)
    video_file = models.ForeignKey("common.File", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    overall_comment = models.TextField(blank=True, default="")
    status = models.CharField(max_length=24, default="invited")
    consent_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "test_participants"
        constraints = [models.UniqueConstraint(fields=["session","contact"], name="rd_test_participants_key")]


class Question(OrganizationScopedModel):
    session = models.ForeignKey("TestSession", on_delete=models.PROTECT, related_name="+")
    position = models.PositiveIntegerField()
    prompt = models.TextField()
    kind = models.CharField(max_length=32)
    required = models.BooleanField(default=True)

    class Meta:
        db_table = "questions"
        constraints = [models.UniqueConstraint(fields=["session","position"], name="rd_questions_key")]


class Response(OrganizationScopedModel):
    participant = models.ForeignKey("TestParticipant", on_delete=models.PROTECT, related_name="+")
    question = models.ForeignKey("Question", on_delete=models.PROTECT, related_name="+")
    session = models.ForeignKey("TestSession", on_delete=models.PROTECT, related_name="+")
    text_value = models.TextField(blank=True, default="")
    rating_value = models.PositiveIntegerField(blank=True, null=True)

    class Meta:
        db_table = "responses"
        constraints = [models.UniqueConstraint(fields=["participant","question"], name="rd_responses_key")]


class Bug(OrganizationScopedModel):
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT, related_name="+")
    build = models.ForeignKey("releases.Build", on_delete=models.PROTECT, related_name="+")
    session = models.ForeignKey("TestSession", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    participant = models.ForeignKey("TestParticipant", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    title = models.CharField(max_length=255)
    description = models.TextField()
    steps = models.TextField()
    expected = models.TextField()
    actual = models.TextField()
    severity = models.CharField(max_length=32)
    status = models.CharField(max_length=24, default="open")
    owner_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    fixed_build = models.ForeignKey("releases.Build", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    verified_build = models.ForeignKey("releases.Build", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    evidence_file = models.ForeignKey("common.File", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    duplicate_of = models.ForeignKey("self", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    not_applicable_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "bugs"
