from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView

from accounts.permissions import StaffRequiredMixin

from .forms import AdvocateForm
from .models import Advocate


class AdvocateListView(StaffRequiredMixin, ListView):
    model = Advocate
    template_name = "advocates/advocate_list.html"
    context_object_name = "advocates"
    paginate_by = 10

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(phone__icontains=query)
                | Q(email__icontains=query)
                | Q(specialization__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
        return context


class AdvocateDetailView(StaffRequiredMixin, DetailView):
    model = Advocate
    template_name = "advocates/advocate_detail.html"


class AdvocateCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Advocate
    form_class = AdvocateForm
    template_name = "advocates/advocate_form.html"
    success_url = reverse_lazy("advocates:list")
    success_message = "Advocate “%(name)s” was added successfully."
