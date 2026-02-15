from django.contrib import admin

from .models import BackgroundCheckResult, BackgroundCheckRun, CheckIntegration, CompanyCheckPolicy


@admin.register(CompanyCheckPolicy)
class CompanyCheckPolicyAdmin(admin.ModelAdmin):
    list_display = ("company", "enabled", "cadence", "next_run_at", "timezone_name", "updated_at")
    list_filter = ("enabled", "cadence", "timezone_name")
    search_fields = ("company__name", "company__organisation_number")


@admin.register(CheckIntegration)
class CheckIntegrationAdmin(admin.ModelAdmin):
    list_display = ("name", "enabled", "integration_type", "identifier_mode", "method", "url", "timeout_seconds")
    list_filter = ("enabled", "integration_type", "identifier_mode", "method")
    search_fields = ("name", "url")


class BackgroundCheckResultInline(admin.TabularInline):
    model = BackgroundCheckResult
    extra = 0
    readonly_fields = ("employee", "integration", "status", "http_status", "created_at")
    fields = ("employee", "integration", "status", "http_status", "created_at")


@admin.register(BackgroundCheckRun)
class BackgroundCheckRunAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "company",
        "status",
        "started_at",
        "finished_at",
        "total_checks",
        "completed_checks",
        "failed_checks",
    )
    list_filter = ("status", "company")
    search_fields = ("company__name", "company__organisation_number")
    readonly_fields = ("created_at", "updated_at")
    inlines = [BackgroundCheckResultInline]


@admin.register(BackgroundCheckResult)
class BackgroundCheckResultAdmin(admin.ModelAdmin):
    list_display = ("id", "run", "employee", "integration", "status", "http_status", "created_at")
    list_filter = ("status", "integration")
    search_fields = (
        "employee__personnummer",
        "employee__user__email",
        "integration__name",
        "run__company__name",
    )
    readonly_fields = ("created_at",)
