from django.urls import path
from . import views

urlpatterns = [
    path("posts/", views.post_list, name="post_list"),
    path("posts/<int:pk>/", views.post_detail, name="post_detail"),
    path("tweets/", views.post_list, name="tweet_list"),
    path("tweets/<int:pk>/", views.post_detail, name="tweet_detail"),
]
