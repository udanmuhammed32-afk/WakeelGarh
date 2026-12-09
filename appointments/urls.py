from django.urls import path

from . import views

app_name = "appointments"

urlpatterns = [
    path("", views.AppointmentListView.as_view(), name="list"),
    path("schedule/", views.LawyerScheduleView.as_view(), name="schedule"),
    path("book/<int:lawyer_pk>/", views.BookAppointmentView.as_view(), name="book"),
    path("<int:pk>/", views.AppointmentDetailView.as_view(), name="detail"),
    path("<int:pk>/accept/", views.AcceptView.as_view(), name="accept"),
    path("<int:pk>/reject/", views.RejectView.as_view(), name="reject"),
    path("<int:pk>/cancel/", views.CancelView.as_view(), name="cancel"),
    path("<int:pk>/complete/", views.CompleteView.as_view(), name="complete"),
    path("<int:pk>/reschedule/", views.RescheduleView.as_view(), name="reschedule"),
    path("<int:pk>/reschedule/respond/", views.RespondProposalView.as_view(), name="respond"),
    path("<int:pk>/open-case/", views.OpenCaseView.as_view(), name="open_case"),
]
