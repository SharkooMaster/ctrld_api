from django.contrib.auth import authenticate, get_user_model
from rest_framework import serializers

from .models import Profile
from org.models import Company

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=8, write_only=True)

    # Optional: create company at the same time
    company_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    organisation_number = serializers.CharField(max_length=64, required=False, allow_blank=True)
    company_address_line1 = serializers.CharField(max_length=255, required=False, allow_blank=True)
    company_phone_number = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate_email(self, value: str) -> str:
        value = value.strip().lower()
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def create(self, validated_data):
        email = validated_data["email"]
        first_name = validated_data["first_name"].strip()
        last_name = validated_data["last_name"].strip()
        password = validated_data["password"]

        company = None
        company_name = (validated_data.get("company_name") or "").strip()
        org_number = (validated_data.get("organisation_number") or "").strip()
        if company_name and org_number:
            company, _ = Company.objects.get_or_create(
                organisation_number=org_number,
                defaults={
                    "name": company_name,
                    "address_line1": (validated_data.get("company_address_line1") or "").strip(),
                    "phone_number": (validated_data.get("company_phone_number") or "").strip(),
                },
            )

        user = User.objects.create_user(
            username=email,  # Django's User requires a username; we use email.
            email=email,
            first_name=first_name,
            last_name=last_name,
            password=password,
        )

        # Profile is created via signal; attach company if provided.
        if company is not None:
            Profile.objects.filter(user=user).update(company=company)

        return user


class UserMeSerializer(serializers.ModelSerializer):
    company_id = serializers.IntegerField(source="profile.company_id", read_only=True)

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "company_id")


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        password = attrs["password"]
        user = authenticate(username=email, password=password)
        if not user:
            raise serializers.ValidationError("Invalid email or password.")
        attrs["user"] = user
        return attrs

