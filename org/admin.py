from django.contrib import admin

from .models import Company, Employee


class EmployeeInline(admin.TabularInline):
    model = Employee
    extra = 0
    autocomplete_fields = ["user"]
    fields = ("user", "personnummer", "position", "phone_number")


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "organisation_number", "phone_number", "city", "country", "updated_at")
    search_fields = ("name", "organisation_number")
    list_filter = ("country",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [EmployeeInline]


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("user", "company", "personnummer", "position", "phone_number", "updated_at")
    search_fields = (
        "personnummer",
        "user__email",
        "user__username",
        "user__first_name",
        "user__last_name",
        "company__name",
        "company__organisation_number",
    )
    list_filter = ("company",)
    autocomplete_fields = ["user", "company"]
    readonly_fields = ("created_at", "updated_at")
