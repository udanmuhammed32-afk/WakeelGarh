from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.permissions import StaffRequiredMixin
from activity.models import ActivityLog
from activity.services import log_activity
from cases.models import CaseFile

from .forms import TaskForm
from .models import Task

FILTERS = {"pending": "Pending", "overdue": "Overdue", "completed": "Completed", "all": "All"}


def safe_next_url(request, fallback):
    """Return ?next= / POST next only if it points to this site."""
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return fallback


class TaskListView(StaffRequiredMixin, ListView):
    template_name = "tasks/task_list.html"
    context_object_name = "tasks"
    paginate_by = 15

    def get_filter(self):
        value = self.request.GET.get("show", "pending")
        return value if value in FILTERS else "pending"

    def get_queryset(self):
        tasks = Task.objects.select_related("case", "advocate")
        show = self.get_filter()
        if show == "pending":
            tasks = tasks.open()
        elif show == "overdue":
            tasks = tasks.overdue()
        elif show == "completed":
            tasks = tasks.completed().order_by("-completed_at")

        priority = self.request.GET.get("priority", "")
        if priority in Task.Priority.values:
            tasks = tasks.filter(priority=priority)

        query = self.request.GET.get("q", "").strip()
        if query:
            tasks = tasks.filter(
                Q(title__icontains=query)
                | Q(description__icontains=query)
                | Q(case__case_number__icontains=query)
                | Q(advocate__name__icontains=query)
            )
        return tasks

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            show=self.get_filter(),
            filters=FILTERS,
            priorities=Task.Priority.values,
            selected_priority=self.request.GET.get("priority", ""),
            query=self.request.GET.get("q", "").strip(),
            counts={
                "pending": Task.objects.open().count(),
                "overdue": Task.objects.overdue().count(),
                "completed": Task.objects.completed().count(),
            },
            today=timezone.localdate(),
        )
        return context


class TaskFormMixin(StaffRequiredMixin, SuccessMessageMixin):
    model = Task
    form_class = TaskForm
    template_name = "tasks/task_form.html"

    def get_success_url(self):
        return safe_next_url(self.request, reverse_lazy("tasks:list"))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["next_url"] = safe_next_url(self.request, "")
        return context

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class TaskCreateView(TaskFormMixin, CreateView):
    success_message = "Task “%(title)s” was added."

    def get_initial(self):
        """?case=<id> (from a case page) links the task to that case and its advocate."""
        initial = super().get_initial()
        case = CaseFile.objects.filter(pk=self.request.GET.get("case") or None).first()
        if case:
            initial.update(case=case, advocate=case.advocate_id)
        initial.setdefault("due_date", timezone.localdate())
        return initial

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class TaskUpdateView(TaskFormMixin, UpdateView):
    context_object_name = "task"
    success_message = "Task “%(title)s” was updated."

    def form_valid(self, form):
        was_completed = Task.objects.get(pk=self.object.pk).is_completed
        response = super().form_valid(form)
        if self.object.is_completed and not was_completed:
            log_activity(
                self.request.user,
                ActivityLog.Action.TASK_COMPLETED,
                obj=self.object,
                case=self.object.case,
                description=f"Task “{self.object.title}” was completed.",
            )
        return response


class TaskCompleteView(StaffRequiredMixin, View):
    """POST only: mark a task as completed."""

    http_method_names = ["post"]

    def post(self, request, pk):
        task = get_object_or_404(Task, pk=pk)
        if task.mark_complete():
            log_activity(
                request.user,
                ActivityLog.Action.TASK_COMPLETED,
                obj=task,
                case=task.case,
                description=f"Task “{task.title}” was completed.",
            )
            messages.success(request, f"Task “{task.title}” marked as completed.")
        else:
            messages.info(request, f"Task “{task.title}” was already completed.")
        return redirect(safe_next_url(request, reverse_lazy("tasks:list")))


class TaskDeleteView(StaffRequiredMixin, DeleteView):
    """GET shows a confirmation page; only POST deletes."""

    model = Task
    template_name = "tasks/task_confirm_delete.html"
    context_object_name = "task"
    success_url = reverse_lazy("tasks:list")

    def form_valid(self, form):
        title = self.object.title
        response = super().form_valid(form)
        messages.success(self.request, f"Task “{title}” was deleted.")
        return response
