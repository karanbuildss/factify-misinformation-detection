from django.urls import path
from . import views

urlpatterns = [
    path("predict/", views.predict_view, name="bert_predict"),
    path(
        "api/prediction-graph/<int:record_id>/",
        views.prediction_graph_api,
        name="prediction_graph_api",
    ),
]
