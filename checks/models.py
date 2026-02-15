from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import models
from django.utils import timezone


class Cadence(models.TextChoices):
    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"
    CUSTOM_DAYS = "custom_days", "Custom (every N days)"


class IdentifierMode(models.TextChoices):
    PERSONNUMMER = "personnummer", "Personnummer"
    FULL_NAME = "full_name", "Full name"
    PERSONNUMMER_OR_NAME = "personnummer_or_name", "Personnummer or full name"


class IntegrationType(models.TextChoices):
    HTTP_TEMPLATE = "http_template", "HTTP Template (admin-configured)"


class CompanyCheckPolicy(models.Model):
    company = models.OneToOneField(
        "org.Company",
        on_delete=models.CASCADE,
        related_name="check_policy",
    )

    enabled = models.BooleanField(default=True)
    cadence = models.CharField(max_length=32, choices=Cadence.choices, default=Cadence.WEEKLY)
    every_n_days = models.PositiveIntegerField(default=7)
    weekday = models.PositiveSmallIntegerField(
        default=0,
        help_text="For weekly cadence: 0=Mon ... 6=Sun",
    )
    day_of_month = models.PositiveSmallIntegerField(
        default=1,
        help_text="For monthly cadence: 1-28 (safe across all months)",
    )
    timezone_name = models.CharField(max_length=64, default="UTC")
    run_time = models.TimeField(default=time(2, 0))  # local time in timezone_name

    next_run_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_run_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Policy(company_id={self.company_id}, cadence={self.cadence}, enabled={self.enabled})"

    def _tz(self) -> ZoneInfo:
        try:
            return ZoneInfo(self.timezone_name)
        except Exception:
            return ZoneInfo("UTC")

    def compute_next_run_at(self, *, now: datetime | None = None) -> datetime:
        """
        Compute the next_run_at in UTC based on cadence + timezone + run_time.
        """
        if now is None:
            now = timezone.now()

        tz = self._tz()
        local_now = now.astimezone(tz)

        def at_run_time(dt: datetime) -> datetime:
            return dt.replace(
                hour=self.run_time.hour,
                minute=self.run_time.minute,
                second=0,
                microsecond=0,
            )

        if self.cadence == Cadence.DAILY:
            candidate_local = at_run_time(local_now)
            if candidate_local <= local_now:
                candidate_local = candidate_local + timedelta(days=1)
        elif self.cadence == Cadence.WEEKLY:
            target = int(self.weekday) % 7
            base = at_run_time(local_now)
            days_ahead = (target - base.weekday()) % 7
            candidate_local = base + timedelta(days=days_ahead)
            if candidate_local <= local_now:
                candidate_local = candidate_local + timedelta(days=7)
        elif self.cadence == Cadence.MONTHLY:
            day = min(max(int(self.day_of_month), 1), 28)
            base = at_run_time(local_now)
            candidate_local = base.replace(day=day)
            if candidate_local <= local_now:
                # move to first day of next month then set day
                first_next_month = (base.replace(day=1) + timedelta(days=32)).replace(day=1)
                candidate_local = first_next_month.replace(day=day)
        else:  # CUSTOM_DAYS
            n = max(int(self.every_n_days or 1), 1)
            candidate_local = at_run_time(local_now)
            if candidate_local <= local_now:
                candidate_local = candidate_local + timedelta(days=n)

        return candidate_local.astimezone(timezone.utc)


class CheckIntegration(models.Model):
    """
    Admin-configurable integration. Keep it constrained so it stays safe.
    """

    name = models.CharField(max_length=255, unique=True)
    enabled = models.BooleanField(default=True)
    integration_type = models.CharField(
        max_length=64, choices=IntegrationType.choices, default=IntegrationType.HTTP_TEMPLATE
    )
    identifier_mode = models.CharField(max_length=32, choices=IdentifierMode.choices, default=IdentifierMode.PERSONNUMMER)

    method = models.CharField(max_length=16, default="POST")
    url = models.URLField(help_text="Full URL to call, e.g. https://api.vendor.com/check")
    timeout_seconds = models.PositiveIntegerField(default=20)

    # Templates (restricted placeholders) rendered server-side
    headers_template = models.JSONField(default=dict, blank=True)
    body_template = models.JSONField(default=dict, blank=True)

    # Optional: reference a secret key name; your code resolves it from env/secret manager
    secret_key_name = models.CharField(max_length=255, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self) -> str:
        return self.name


class BackgroundCheckRun(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    company = models.ForeignKey("org.Company", on_delete=models.CASCADE, related_name="check_runs")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    total_checks = models.PositiveIntegerField(default=0)
    completed_checks = models.PositiveIntegerField(default=0)
    failed_checks = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Run(company_id={self.company_id}, status={self.status}, id={self.id})"


class BackgroundCheckResult(models.Model):
    class Status(models.TextChoices):
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    run = models.ForeignKey(BackgroundCheckRun, on_delete=models.CASCADE, related_name="results")
    employee = models.ForeignKey("org.Employee", on_delete=models.CASCADE, related_name="check_results")
    integration = models.ForeignKey(CheckIntegration, on_delete=models.PROTECT, related_name="results")

    status = models.CharField(max_length=16, choices=Status.choices)
    http_status = models.IntegerField(null=True, blank=True)
    error = models.TextField(blank=True, default="")
    response_json = models.JSONField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "employee", "integration"], name="unique_result_per_run")
        ]

    def __str__(self) -> str:
        return f"Result(run_id={self.run_id}, employee_id={self.employee_id}, integration_id={self.integration_id})"
