from django.urls import path
from . import views

urlpatterns = [
    path("", views.annotation_list, name="annotation_list"),
    path("post/<int:pk>/", views.annotate_post, name="annotate_post"),
    path("tweet/<int:pk>/", views.annotate_post, name="annotate_tweet"),
]
