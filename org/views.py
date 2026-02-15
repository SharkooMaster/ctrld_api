from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import Profile
from .models import Company, Employee
from .serializers import (
    CompanySerializer,
    EmployeeCreateSerializer,
    EmployeeSerializer,
)


class IsInCompany(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        profile = getattr(request.user, "profile", None)
        return bool(profile and profile.company_id)


class CompanyViewSet(viewsets.ModelViewSet):
    serializer_class = CompanySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # User can only see their own company
        company_id = getattr(getattr(self.request.user, "profile", None), "company_id", None)
        if not company_id:
            return Company.objects.none()
        return Company.objects.filter(id=company_id)

    def perform_create(self, serializer):
        company = serializer.save()
        Profile.objects.update_or_create(user=self.request.user, defaults={"company": company})

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def mine(self, request):
        company_id = getattr(getattr(request.user, "profile", None), "company_id", None)
        if not company_id:
            return Response({"detail": "No company assigned."}, status=404)
        company = Company.objects.get(id=company_id)
        return Response(CompanySerializer(company).data)


class EmployeeViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsInCompany]

    def get_queryset(self):
        company_id = self.request.user.profile.company_id
        return Employee.objects.select_related("user", "company").filter(company_id=company_id)

    def get_serializer_class(self):
        if self.action == "create":
            return EmployeeCreateSerializer
        return EmployeeSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        employee = serializer.save()
        return Response(EmployeeSerializer(employee).data, status=201)

