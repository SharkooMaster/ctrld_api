from __future__ import annotations

import logging

import requests
from celery import shared_task
from django.db.models import F
from django.utils import timezone

from org.models import Employee

from .integrations import build_request_from_templates
from .models import (
    BackgroundCheckResult,
    BackgroundCheckRun,
    CheckIntegration,
    CompanyCheckPolicy,
    IdentifierMode,
)

log = logging.getLogger(__name__)


@shared_task
def enqueue_due_checks():
    """
    Runs frequently (Celery beat). It enqueues checks for companies whose policy is due.
    """
    now = timezone.now()

    # Ensure all enabled policies have next_run_at set
    unset = CompanyCheckPolicy.objects.filter(enabled=True, next_run_at__isnull=True)
    for policy in unset.iterator():
        policy.next_run_at = policy.compute_next_run_at(now=now)
        policy.save(update_fields=["next_run_at"])

    due_policies = (
        CompanyCheckPolicy.objects.select_related("company")
        .filter(enabled=True, next_run_at__lte=now)
        .order_by("next_run_at")
    )

    integrations = list(CheckIntegration.objects.filter(enabled=True).order_by("id"))
    if not integrations:
        return

    for policy in due_policies.iterator():
        company = policy.company

        employees_qs = Employee.objects.select_related("user", "company").filter(company=company)
        employee_count = employees_qs.count()
        total = employee_count * len(integrations)

        run = BackgroundCheckRun.objects.create(
            company=company,
            status=BackgroundCheckRun.Status.RUNNING,
            started_at=now,
            total_checks=total,
        )

        # Advance policy schedule
        policy.last_run_at = now
        policy.next_run_at = policy.compute_next_run_at(now=now)
        policy.save(update_fields=["last_run_at", "next_run_at"])

        if total == 0:
            run.status = BackgroundCheckRun.Status.SUCCEEDED
            run.finished_at = now
            run.save(update_fields=["status", "finished_at"])
            continue

        for employee in employees_qs.iterator():
            for integration in integrations:
                execute_integration_check.delay(run.id, employee.id, integration.id)


@shared_task(bind=True, autoretry_for=(requests.RequestException,), retry_backoff=True, retry_kwargs={"max_retries": 3})
def execute_integration_check(self, run_id: int, employee_id: int, integration_id: int):
    now = timezone.now()
    run = BackgroundCheckRun.objects.get(id=run_id)
    employee = Employee.objects.select_related("user", "company").get(id=employee_id)
    integration = CheckIntegration.objects.get(id=integration_id)

    user = employee.user
    company = employee.company

    personnummer = employee.personnummer
    first_name = user.first_name or ""
    last_name = user.last_name or ""

    # Minimal guard: if integration requires personnummer but we don't have it, fail fast.
    if integration.identifier_mode == IdentifierMode.PERSONNUMMER and not personnummer:
        _record_result(
            run=run,
            employee=employee,
            integration=integration,
            status=BackgroundCheckResult.Status.FAILED,
            http_status=None,
            response_json=None,
            error="Missing personnummer for employee.",
        )
        _bump_run_counters(run_id=run_id, failed=True, now=now)
        return

    headers, body = build_request_from_templates(
        headers_template=integration.headers_template,
        body_template=integration.body_template,
        personnummer=personnummer,
        first_name=first_name,
        last_name=last_name,
        company_name=company.name,
        organisation_number=company.organisation_number,
        secret_key_name=integration.secret_key_name,
    )

    # Help JSON APIs by default
    headers.setdefault("Accept", "application/json")
    headers.setdefault("Content-Type", "application/json")

    try:
        resp = requests.request(
            method=integration.method.upper(),
            url=integration.url,
            headers=headers,
            json=body,
            timeout=integration.timeout_seconds,
        )
        http_status = resp.status_code
        try:
            response_json = resp.json()
        except Exception:
            response_json = {"raw_text": resp.text}

        ok = 200 <= http_status < 300
        status = BackgroundCheckResult.Status.SUCCEEDED if ok else BackgroundCheckResult.Status.FAILED
        error = "" if ok else f"HTTP {http_status}"

        _record_result(
            run=run,
            employee=employee,
            integration=integration,
            status=status,
            http_status=http_status,
            response_json=response_json,
            error=error,
        )
        _bump_run_counters(run_id=run_id, failed=not ok, now=now)
    except Exception as e:
        _record_result(
            run=run,
            employee=employee,
            integration=integration,
            status=BackgroundCheckResult.Status.FAILED,
            http_status=None,
            response_json=None,
            error=str(e),
        )
        _bump_run_counters(run_id=run_id, failed=True, now=now)
        raise


def _record_result(*, run, employee, integration, status, http_status, response_json, error: str):
    # Avoid crashing the task if a duplicate slips through.
    BackgroundCheckResult.objects.update_or_create(
        run=run,
        employee=employee,
        integration=integration,
        defaults={
            "status": status,
            "http_status": http_status,
            "response_json": response_json,
            "error": error or "",
        },
    )


def _bump_run_counters(*, run_id: int, failed: bool, now):
    update = {"completed_checks": F("completed_checks") + 1}
    if failed:
        update["failed_checks"] = F("failed_checks") + 1
    BackgroundCheckRun.objects.filter(id=run_id).update(**update)

    run = BackgroundCheckRun.objects.get(id=run_id)
    if run.finished_at is not None:
        return
    if run.completed_checks >= run.total_checks and run.total_checks > 0:
        run.finished_at = now
        run.status = BackgroundCheckRun.Status.SUCCEEDED if run.failed_checks == 0 else BackgroundCheckRun.Status.FAILED
        run.save(update_fields=["finished_at", "status"])

