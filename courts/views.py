from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from accounts.permissions import StaffRequiredMixin

from .forms import CourtForm
from .models import Court


class CourtListView(StaffRequiredMixin, ListView):
    model = Court
    template_name = "courts/court_list.html"
    context_object_name = "courts"
    paginate_by = 15

    def get_queryset(self):
        courts = Court.objects.all()
        query = self.request.GET.get("q", "").strip()
        court_type = self.request.GET.get("type", "")
        if query:
            courts = courts.filter(
                Q(name__icontains=query) | Q(city__icontains=query) | Q(address__icontains=query)
            )
        if court_type in Court.CourtType.values:
            courts = courts.filter(court_type=court_type)
        return courts

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
        context["selected_type"] = self.request.GET.get("type", "")
        context["court_types"] = Court.CourtType.choices
        return context


class CourtDetailView(StaffRequiredMixin, DetailView):
    model = Court
    template_name = "courts/court_detail.html"
    context_object_name = "court"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["related_cases"] = self.object.related_cases()[:20]
        return context


class CourtCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Court
    form_class = CourtForm
    template_name = "courts/court_form.html"
    success_url = reverse_lazy("courts:list")
    success_message = "Court “%(name)s” was added to the directory."


class CourtUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Court
    form_class = CourtForm
    template_name = "courts/court_form.html"
    context_object_name = "court"
    success_message = "Court “%(name)s” was updated."
