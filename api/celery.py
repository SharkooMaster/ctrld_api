import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "api.settings")

app = Celery("api")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Periodic scheduler (single schedule; per-company cadence handled in DB)
app.conf.beat_schedule = {
    "checks.enqueue_due_checks": {
        "task": "checks.tasks.enqueue_due_checks",
        "schedule": 60.0,  # every minute
    },
}

