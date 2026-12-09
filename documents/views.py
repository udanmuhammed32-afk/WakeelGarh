from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView

from accounts.permissions import StaffRequiredMixin
from activity.models import ActivityLog
from activity.services import log_activity
from cases.models import CaseFile

from .forms import DocumentForm
from .models import ALLOWED_EXTENSIONS, Document, max_upload_bytes


class DocumentListView(StaffRequiredMixin, ListView):
    template_name = "documents/document_list.html"
    context_object_name = "documents"
    paginate_by = 15

    def get_queryset(self):
        documents = Document.objects.select_related("case", "requirement", "uploaded_by")
        category = self.request.GET.get("category", "")
        if category in Document.Category.values:
            documents = documents.filter(category=category)
        query = self.request.GET.get("q", "").strip()
        if query:
            documents = documents.filter(
                Q(title__icontains=query)
                | Q(case__case_number__icontains=query)
                | Q(case__title__icontains=query)
            )
        return documents

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Document.Category.values
        context["selected_category"] = self.request.GET.get("category", "")
        context["query"] = self.request.GET.get("q", "").strip()
        return context


class DocumentDetailView(StaffRequiredMixin, DetailView):
    model = Document
    template_name = "documents/document_detail.html"
    context_object_name = "document"

    def get_queryset(self):
        return Document.objects.select_related("case", "requirement", "uploaded_by")


class DocumentUploadView(StaffRequiredMixin, CreateView):
    model = Document
    form_class = DocumentForm
    template_name = "documents/document_form.html"

    def get_initial(self):
        initial = super().get_initial()
        case = CaseFile.objects.filter(pk=self.request.GET.get("case") or None).first()
        if case:
            initial["case"] = case
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["allowed_extensions"] = ", ".join(ext.upper() for ext in ALLOWED_EXTENSIONS)
        context["max_mb"] = max_upload_bytes() // (1024 * 1024)
        return context

    def form_valid(self, form):
        form.instance.uploaded_by = self.request.user
        response = super().form_valid(form)
        document = self.object
        log_activity(
            self.request.user,
            ActivityLog.Action.DOCUMENT_UPLOADED,
            obj=document,
            case=document.case,
            description=f"{document.get_category_display()} “{document.title}” uploaded "
            f"to case {document.case.case_number}.",
        )
        messages.success(self.request, f"Document “{document.title}” was uploaded.")
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)

    def get_success_url(self):
        return self.object.case.get_absolute_url() + "#documents"


class DocumentDownloadView(StaffRequiredMixin, View):
    """Streams the file to logged-in staff only. There is no public media URL."""

    def get(self, request, pk):
        document = get_object_or_404(Document, pk=pk)
        try:
            handle = document.file.open("rb")
        except (FileNotFoundError, OSError, ValueError) as exc:
            raise Http404("The file for this document is missing.") from exc
        return FileResponse(handle, as_attachment=True, filename=document.filename)


class DocumentShareToggleView(StaffRequiredMixin, View):
    """POST only: share or stop sharing a document with the case's client."""

    http_method_names = ["post"]

    def post(self, request, pk):
        document = get_object_or_404(Document, pk=pk)
        document.shared_with_client = not document.shared_with_client
        document.save(update_fields=["shared_with_client"])
        if document.shared_with_client:
            messages.success(request, f"“{document.title}” is now visible to the client.")
        else:
            messages.success(request, f"“{document.title}” is no longer shared with the client.")
        return redirect("documents:detail", pk=document.pk)


class DocumentDeleteView(StaffRequiredMixin, DeleteView):
    """GET shows a confirmation page; POST deletes the record and its file."""

    model = Document
    template_name = "documents/document_confirm_delete.html"
    context_object_name = "document"

    def form_valid(self, form):
        document = self.object
        case = document.case
        requirement = document.requirement
        title = document.title
        stored_file = document.file
        document.delete()
        # Remove the file from disk after the record is gone.
        if stored_file:
            stored_file.storage.delete(stored_file.name)
        messages.success(self.request, f"Document “{title}” was deleted.")
        if case is not None:
            return redirect(case.get_absolute_url() + "#documents")
        if requirement is not None:
            return redirect("requirements:detail", pk=requirement.pk)
        return redirect("documents:list")
