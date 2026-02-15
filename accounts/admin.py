from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from org.models import Employee

from .models import Profile

User = get_user_model()


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "company", "updated_at")
    search_fields = (
        "user__email",
        "user__username",
        "user__first_name",
        "user__last_name",
        "company__name",
        "company__organisation_number",
    )
    list_filter = ("company",)
    autocomplete_fields = ("user", "company")
    readonly_fields = ("created_at", "updated_at")


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 0
    autocomplete_fields = ("company",)


class EmployeeInline(admin.StackedInline):
    model = Employee
    can_delete = True
    extra = 0
    autocomplete_fields = ("company",)


# Enhance built-in User admin to show Profile + Employee on the user page
try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    inlines = [ProfileInline, EmployeeInline]
