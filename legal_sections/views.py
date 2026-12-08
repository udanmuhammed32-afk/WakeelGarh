from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import DetailView, ListView

from accounts.permissions import StaffRequiredMixin
from cases.models import CaseFile

from . import services
from .forms import LinkSectionsForm, SectionSearchForm
from .models import CaseLegalSection, LegalAct, LegalSection

MAX_LINK_CANDIDATES = 50  # keep the Manage page short; users can refine their search


class ActListView(StaffRequiredMixin, ListView):
    """All legal acts with the number of active sections stored for each."""

    template_name = "legal_sections/act_list.html"
    context_object_name = "acts"

    def get_queryset(self):
        return LegalAct.objects.annotate(
            section_count=Count("sections", filter=Q(sections__is_active=True))
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = SectionSearchForm()
        return context


class ActDetailView(StaffRequiredMixin, ListView):
    """One act and a table of its active sections."""

    template_name = "legal_sections/act_detail.html"
    context_object_name = "sections"
    paginate_by = 20

    def get_queryset(self):
        self.act = get_object_or_404(LegalAct, pk=self.kwargs["pk"])
        return services.search_sections(act_id=self.act.pk)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["act"] = self.act
        context["search_form"] = SectionSearchForm(initial={"act": self.act})
        return context


class SectionSearchView(StaffRequiredMixin, ListView):
    """Search sections by text and/or filter them by act."""

    template_name = "legal_sections/section_search.html"
    context_object_name = "sections"
    paginate_by = 20

    def get_queryset(self):
        self.form = SectionSearchForm(self.request.GET or None)
        if self.form.is_valid():
            act = self.form.cleaned_data["act"]
            return services.search_sections(self.form.cleaned_data["q"], act.pk if act else None)
        return services.search_sections()  # empty or invalid filters: show everything

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = self.form
        context["query"] = self.request.GET.get("q", "").strip()
        return context


class SectionDetailView(StaffRequiredMixin, DetailView):
    model = LegalSection
    template_name = "legal_sections/section_detail.html"
    context_object_name = "section"

    def get_queryset(self):
        return LegalSection.objects.select_related("act")


class ManageCaseSectionsView(StaffRequiredMixin, View):
    """Search sections and link the chosen ones to an existing case (POST)."""

    template_name = "legal_sections/manage_case_sections.html"

    def get_case(self):
        return get_object_or_404(
            CaseFile.objects.select_related("client"), pk=self.kwargs["case_id"]
        )

    def render_page(self, request, case, link_form):
        search_form = SectionSearchForm(request.GET or None)
        query, act_id = "", None
        if search_form.is_valid():
            query = search_form.cleaned_data["q"]
            act_id = search_form.cleaned_data["act"].pk if search_form.cleaned_data["act"] else None
        linked_ids = case.section_links.values_list("legal_section_id", flat=True)
        candidates = services.search_sections(query, act_id).exclude(pk__in=linked_ids)
        context = {
            "case": case,
            "links": case.section_links.select_related("legal_section__act"),
            "search_form": search_form,
            "link_form": link_form,
            "candidates": candidates[:MAX_LINK_CANDIDATES],
            "more_results": candidates.count() > MAX_LINK_CANDIDATES,
        }
        return render(request, self.template_name, context)

    def get(self, request, case_id):
        return self.render_page(request, self.get_case(), LinkSectionsForm())

    def post(self, request, case_id):
        case = self.get_case()
        form = LinkSectionsForm(request.POST)
        if not form.is_valid():
            messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
            return self.render_page(request, case, form)

        linked, already = services.link_sections_to_case(
            case, form.cleaned_data["sections"], form.cleaned_data["notes"]
        )
        if linked:
            names = ", ".join(f"{s.act.short_name} s.{s.section_number}" for s in linked)
            messages.success(request, f"Linked to case {case.case_number}: {names}.")
        if already:
            names = ", ".join(f"{s.act.short_name} s.{s.section_number}" for s in already)
            messages.info(request, f"Already linked (not duplicated): {names}.")
        return redirect(case)


class RemoveCaseSectionView(StaffRequiredMixin, View):
    """POST only: remove one case↔section link. The legal section itself is kept."""

    http_method_names = ["post"]

    def post(self, request, case_id, link_id):
        link = get_object_or_404(
            CaseLegalSection.objects.select_related("case", "legal_section__act"),
            pk=link_id,
            case_id=case_id,
        )
        section = link.legal_section
        link.delete()
        messages.success(
            request,
            f"Removed {section.act.short_name} s.{section.section_number} "
            f"from case {link.case.case_number}.",
        )
        return redirect(link.case)
