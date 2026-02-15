from django.db import models


class Company(models.Model):
    name = models.CharField(max_length=255)
    organisation_number = models.CharField(max_length=64, unique=True)
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True, default="")
    postal_code = models.CharField(max_length=32, blank=True, default="")
    city = models.CharField(max_length=128, blank=True, default="")
    country = models.CharField(max_length=128, blank=True, default="")
    phone_number = models.CharField(max_length=64, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.organisation_number})"


class Employee(models.Model):
    """
    Employee is connected to a User and (via that) to a Company.

    We also store `company` explicitly for faster queries and integrity checks.
    """

    user = models.OneToOneField(
        "auth.User",
        on_delete=models.CASCADE,
        related_name="employee",
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="employees",
    )

    personnummer = models.CharField(max_length=32, unique=True)
    address_line1 = models.CharField(max_length=255, blank=True, default="")
    address_line2 = models.CharField(max_length=255, blank=True, default="")
    postal_code = models.CharField(max_length=32, blank=True, default="")
    city = models.CharField(max_length=128, blank=True, default="")
    country = models.CharField(max_length=128, blank=True, default="")
    phone_number = models.CharField(max_length=64, blank=True, default="")
    position = models.CharField(max_length=128, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["company_id", "id"]

    def __str__(self) -> str:
        return f"{self.user_id} @ {self.company_id}"
