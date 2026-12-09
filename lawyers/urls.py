from django.urls import path

from . import views

app_name = "lawyers"

urlpatterns = [
    # Public directory
    path("", views.LawyerDirectoryView.as_view(), name="directory"),
    path("<int:pk>/", views.LawyerProfileView.as_view(), name="profile"),
    path("<int:pk>/photo/", views.LawyerPhotoView.as_view(), name="photo"),
    # Clients
    path("<int:pk>/save/", views.FavouriteToggleView.as_view(), name="favourite"),
    path("saved/", views.SavedLawyersView.as_view(), name="saved"),
    # Lawyers
    path("me/profile/", views.LawyerProfileEditView.as_view(), name="edit_profile"),
    path("me/availability/", views.AvailabilityView.as_view(), name="availability"),
    path("me/availability/block/", views.TimeOffAddView.as_view(), name="time_off_add"),
    path(
        "me/availability/block/<int:pk>/delete/",
        views.TimeOffDeleteView.as_view(),
        name="time_off_delete",
    ),
    # Super Admin
    path("verification/", views.VerificationListView.as_view(), name="verification"),
    path("verification/<int:pk>/", views.VerificationReviewView.as_view(), name="review"),
    path("verification/<int:pk>/decide/", views.VerificationDecisionView.as_view(), name="decide"),
    path(
        "verification/<int:pk>/document/",
        views.VerificationDocumentView.as_view(),
        name="verification_document",
    ),
]
