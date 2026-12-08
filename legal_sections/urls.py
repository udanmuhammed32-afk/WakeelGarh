from django.urls import path

from . import views

app_name = "legal_sections"

# "list" (not "act_list") because the shared navbar enables this module's link
# through the contract name legal_sections:list.
urlpatterns = [
    path("", views.ActListView.as_view(), name="list"),
    path("act/<int:pk>/", views.ActDetailView.as_view(), name="act_detail"),
    path("section/<int:pk>/", views.SectionDetailView.as_view(), name="section_detail"),
    path("search/", views.SectionSearchView.as_view(), name="search"),
    path(
        "cases/<int:case_id>/",
        views.ManageCaseSectionsView.as_view(),
        name="manage_case_sections",
    ),
    path(
        "cases/<int:case_id>/links/<int:link_id>/remove/",
        views.RemoveCaseSectionView.as_view(),
        name="remove_case_section",
    ),
]
