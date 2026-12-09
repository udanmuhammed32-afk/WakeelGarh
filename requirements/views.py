"""Legal requirements: clients describe what help they need (no legal advice is generated).

Access (checked on the server for every request):
- Client: only their own requirements.
- Lawyer: only requirements they were selected for or booked against.
- Super Admin: all requirements.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from accounts.permissions import (
    ROLE_ADMIN,
    ROLE_ADVOCATE,
    ROLE_CLIENT,
    AnyRoleRequiredMixin,
    ClientRequiredMixin,
    advocate_of,
    client_of,
    get_user_role,
)
from activity.models import ActivityLog
from activity.services import log_activity
from documents.models import Document
from notifications.services import Event, notify_admins

from .forms import RequirementDocumentForm, RequirementForm
from .models import LegalRequirement


def visible_requirements(user):
    """The requirements this user may see."""
    role = get_user_role(user)
    requirements = LegalRequirement.objects.select_related("client", "selected_advocate", "case")
    if role == ROLE_ADMIN:
        return requirements
    if role == ROLE_CLIENT:
        return requirements.filter(client=client_of(user))
    if role == ROLE_ADVOCATE:
        advocate = advocate_of(user)
        return requirements.filter(
            Q(selected_advocate=advocate) | Q(appointments__advocate=advocate)
        ).distinct()
    return requirements.none()


def _save_documents(requirement, files, user):
    for upload in files:
        Document.objects.create(
            requirement=requirement,
            title=upload.name.rsplit(".", 1)[0][:200] or "Supporting document",
            category=Document.Category.EVIDENCE,
            file=upload,
            uploaded_by=user,
            remarks="Uploaded by the client with the legal requirement.",
            shared_with_client=True,  # the client's own file
        )


class RequirementListView(AnyRoleRequiredMixin, ListView):
    template_name = "requirements/requirement_list.html"
    context_object_name = "requirements"
    paginate_by = 15

    def get_queryset(self):
        requirements = visible_requirements(self.request.user)
        status = self.request.GET.get("status", "")
        if status in LegalRequirement.Status.values:
            requirements = requirements.filter(status=status)
        category = self.request.GET.get("category", "")
        if category in LegalRequirement.Category.values:
            requirements = requirements.filter(category=category)
        query = self.request.GET.get("q", "").strip()
        if query:
            requirements = requirements.filter(
                Q(title__icontains=query)
                | Q(reference__icontains=query)
                | Q(client__name__icontains=query)
            )
        return requirements

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "role": self.role,
                "statuses": LegalRequirement.Status.values,
                "categories": LegalRequirement.Category.values,
                "selected_status": self.request.GET.get("status", ""),
                "selected_category": self.request.GET.get("category", ""),
                "query": self.request.GET.get("q", "").strip(),
            }
        )
        return context


class RequirementCreateView(ClientRequiredMixin, CreateView):
    model = LegalRequirement
    form_class = RequirementForm
    template_name = "requirements/requirement_form.html"

    def get_initial(self):
        initial = super().get_initial()
        initial["city"] = self.client_record.city
        return initial

    def form_valid(self, form):
        with transaction.atomic():
            form.instance.client = self.client_record
            requirement = form.save()
            _save_documents(requirement, form.cleaned_data.get("documents", []), self.request.user)
        self.object = requirement
        log_activity(
            self.request.user,
            ActivityLog.Action.REQUIREMENT_SUBMITTED,
            obj=requirement,
            description=f"{requirement.client.name} submitted requirement {requirement.reference}.",
        )
        notify_admins(
            Event.REQUIREMENT_SUBMITTED,
            "New legal requirement",
            f"{requirement.reference} · {requirement.category} · {requirement.city}",
            url=reverse("requirements:detail", args=[requirement.pk]),
            obj=requirement,
        )
        messages.success(
            self.request,
            f"Your requirement was submitted. Reference number: {requirement.reference}.",
        )
        return redirect(requirement.get_absolute_url())

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class RequirementDetailView(AnyRoleRequiredMixin, DetailView):
    template_name = "requirements/requirement_detail.html"
    context_object_name = "requirement"

    def get_queryset(self):
        return visible_requirements(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        requirement = self.object
        role = self.role
        documents = requirement.documents.select_related("uploaded_by")
        appointments = requirement.appointments.select_related("advocate").order_by(
            "-date", "-start_time"
        )
        if role == ROLE_ADVOCATE:
            appointments = appointments.filter(advocate=advocate_of(self.request.user))
        context.update(
            {
                "role": role,
                "documents": documents,
                "appointments": appointments,
                "document_form": RequirementDocumentForm(),
                "is_owner": role == ROLE_CLIENT,
            }
        )
        return context


class RequirementStatusView(ClientRequiredMixin, View):
    """POST only: the client cancels or marks their requirement resolved."""

    http_method_names = ["post"]
    ALLOWED = {
        "cancel": LegalRequirement.Status.CANCELLED,
        "resolve": LegalRequirement.Status.RESOLVED,
    }

    def post(self, request, pk):
        requirement = get_object_or_404(LegalRequirement, pk=pk, client=self.client_record)
        new_status = self.ALLOWED.get(request.POST.get("action"))
        if new_status is None or not requirement.is_open:
            messages.error(request, "This requirement can no longer be changed.")
            return redirect(requirement.get_absolute_url())
        if (
            new_status == LegalRequirement.Status.CANCELLED
            and requirement.appointments.filter(
                status__in=["Pending", "Confirmed", "Reschedule Requested"]
            ).exists()
        ):
            messages.error(request, "Cancel the active appointment for this requirement first.")
            return redirect(requirement.get_absolute_url())
        requirement.status = new_status
        requirement.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Requirement {requirement.reference} marked {new_status}.")
        return redirect(requirement.get_absolute_url())


class RequirementDocumentAddView(ClientRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        requirement = get_object_or_404(LegalRequirement, pk=pk, client=self.client_record)
        form = RequirementDocumentForm(request.POST, request.FILES)
        if form.is_valid():
            Document.objects.create(
                requirement=requirement,
                title=form.cleaned_data["title"],
                category=Document.Category.EVIDENCE,
                file=form.cleaned_data["file"],
                uploaded_by=request.user,
                shared_with_client=True,
            )
            messages.success(request, "Document added.")
        else:
            errors = "; ".join(e for field in form.errors.values() for e in field)
            messages.error(request, f"Document not added: {errors}")
        return redirect(requirement.get_absolute_url() + "#documents")


class RequirementDocumentDownloadView(AnyRoleRequiredMixin, View):
    """Requirement files are only served to people who may see the requirement."""

    def get(self, request, pk):
        document = get_object_or_404(Document.objects.select_related("requirement"), pk=pk)
        if document.requirement_id is None:
            raise Http404
        if not visible_requirements(request.user).filter(pk=document.requirement_id).exists():
            raise PermissionDenied
        try:
            handle = document.file.open("rb")
        except (FileNotFoundError, OSError, ValueError) as exc:
            raise Http404("The file for this document is missing.") from exc
        return FileResponse(handle, as_attachment=True, filename=document.filename)
