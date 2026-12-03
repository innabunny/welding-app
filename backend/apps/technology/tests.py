"""Проверяем права через настоящие HTTP-маршруты DRF, а не только класс разрешений.

Это важно: наличие IsTechnologyEditor в проекте ничего не защищает,
пока ViewSet явно не использует его.
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase


class TechnologyPermissionsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.master = user_model.objects.create_user(
            username="test_master", role="master"
        )
        cls.technologist = user_model.objects.create_user(
            username="test_technologist", role="technologist"
        )

    def test_unauthenticated_user_cannot_read_cards(self):
        response = self.client.get(reverse("welding-card-list"))
        self.assertEqual(response.status_code, 401)

    def test_master_can_read_cards(self):
        self.client.force_authenticate(user=self.master)
        response = self.client.get(reverse("welding-card-list"))
        self.assertEqual(response.status_code, 200)

    def test_master_cannot_modify_technology(self):
        self.client.force_authenticate(user=self.master)
        for resource in ("part", "seam", "operation", "welding-card"):
            with self.subTest(resource=resource):
                response = self.client.post(
                    reverse(f"{resource}-list"), {}, format="json"
                )
                self.assertEqual(response.status_code, 403)

    def test_technologist_can_create_part(self):
        self.client.force_authenticate(user=self.technologist)
        response = self.client.post(
            reverse("part-list"),
            {"number": "TEST-001", "name": "Тестовая деталь"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
