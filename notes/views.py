from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import UpdateView

from accounts.permissions import StaffRequiredMixin
from cases.models import CaseFile

from .forms import CaseNoteForm
from .models import CaseNote


class NoteCreateView(StaffRequiredMixin, View):
    """POST only: add a note from the case detail page."""

    http_method_names = ["post"]

    def post(self, request, case_id):
        case = get_object_or_404(CaseFile, pk=case_id)
        form = CaseNoteForm(request.POST)
        if form.is_valid():
            note = form.save(commit=False)
            note.case = case
            note.author = request.user
            note.save()
            messages.success(request, "Internal note added.")
        else:
            messages.error(request, " ".join(form.errors.get("body", ["Note was not saved."])))
        return redirect(case.get_absolute_url() + "#case-notes")


class AuthorRequiredMixin:
    """Only the note's author (or a superuser) may edit or delete it."""

    def get_note(self):
        note = get_object_or_404(CaseNote.objects.select_related("case"), pk=self.kwargs["pk"])
        if not note.can_edit(self.request.user):
            raise PermissionDenied("You can only change your own notes.")
        return note


class NoteUpdateView(StaffRequiredMixin, AuthorRequiredMixin, UpdateView):
    form_class = CaseNoteForm
    template_name = "notes/note_form.html"
    context_object_name = "note"

    def get_object(self, queryset=None):
        return self.get_note()

    def form_valid(self, form):
        messages.success(self.request, "Internal note updated.")
        return super().form_valid(form)


class NoteDeleteView(StaffRequiredMixin, AuthorRequiredMixin, View):
    """POST only (the case page asks for confirmation first)."""

    http_method_names = ["post"]

    def post(self, request, pk):
        note = self.get_note()
        case = note.case
        note.delete()
        messages.success(request, "Internal note deleted.")
        return redirect(case.get_absolute_url() + "#case-notes")
