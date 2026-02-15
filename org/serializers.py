from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.models import Profile
from .models import Company, Employee

User = get_user_model()


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = (
            "id",
            "name",
            "organisation_number",
            "address_line1",
            "address_line2",
            "postal_code",
            "city",
            "country",
            "phone_number",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class EmployeeUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name")
        read_only_fields = ("id",)


class EmployeeSerializer(serializers.ModelSerializer):
    user = EmployeeUserSerializer(read_only=True)

    class Meta:
        model = Employee
        fields = (
            "id",
            "user",
            "company",
            "personnummer",
            "address_line1",
            "address_line2",
            "postal_code",
            "city",
            "country",
            "phone_number",
            "position",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "company", "created_at", "updated_at")


class EmployeeCreateSerializer(serializers.Serializer):
    # User fields
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=8, write_only=True)

    # Employee fields
    personnummer = serializers.CharField(max_length=32)
    address_line1 = serializers.CharField(max_length=255, required=False, allow_blank=True)
    address_line2 = serializers.CharField(max_length=255, required=False, allow_blank=True)
    postal_code = serializers.CharField(max_length=32, required=False, allow_blank=True)
    city = serializers.CharField(max_length=128, required=False, allow_blank=True)
    country = serializers.CharField(max_length=128, required=False, allow_blank=True)
    phone_number = serializers.CharField(max_length=64, required=False, allow_blank=True)
    position = serializers.CharField(max_length=128, required=False, allow_blank=True)

    def validate_email(self, value: str) -> str:
        value = value.strip().lower()
        if User.objects.filter(username=value).exists() or User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_personnummer(self, value: str) -> str:
        value = value.strip()
        if Employee.objects.filter(personnummer=value).exists():
            raise serializers.ValidationError("An employee with this personnummer already exists.")
        return value

    def create(self, validated_data):
        request = self.context["request"]
        company = getattr(getattr(request.user, "profile", None), "company", None)
        if company is None:
            raise serializers.ValidationError("Your user is not assigned to a company yet.")

        email = validated_data["email"]
        user = User.objects.create_user(
            username=email,
            email=email,
            first_name=validated_data["first_name"].strip(),
            last_name=validated_data["last_name"].strip(),
            password=validated_data["password"],
        )
        Profile.objects.filter(user=user).update(company=company)

        employee = Employee.objects.create(
            user=user,
            company=company,
            personnummer=validated_data["personnummer"].strip(),
            address_line1=(validated_data.get("address_line1") or "").strip(),
            address_line2=(validated_data.get("address_line2") or "").strip(),
            postal_code=(validated_data.get("postal_code") or "").strip(),
            city=(validated_data.get("city") or "").strip(),
            country=(validated_data.get("country") or "").strip(),
            phone_number=(validated_data.get("phone_number") or "").strip(),
            position=(validated_data.get("position") or "").strip(),
        )
        return employee

