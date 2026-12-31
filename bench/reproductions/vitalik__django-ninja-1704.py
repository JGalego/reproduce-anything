import pytest
from django.db import connections
from django.test import Client
from django.urls import path
from someapp.models import Category

from ninja import NinjaAPI
from ninja.errors import HttpError

api = NinjaAPI(urls_namespace="atomic-requests")


@api.post("/conflict")
def conflict(request):
    Category.objects.create(title="should be rolled back")
    raise HttpError(409, "conflict")


urlpatterns = [path("api/", api.urls)]


@pytest.mark.urls(__name__)
@pytest.mark.django_db(transaction=True)
def test_http_error_rolls_back_atomic_request(monkeypatch):
    monkeypatch.setitem(connections.settings["default"], "ATOMIC_REQUESTS", True)

    response = Client(raise_request_exception=False).post("/api/conflict")

    assert response.status_code >= 400
    assert not Category.objects.exists()
