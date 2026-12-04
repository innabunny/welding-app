"""Проверяем права через настоящие HTTP-маршруты DRF, а не только класс разрешений.

Это важно: наличие IsTechnologyEditor в проекте ничего не защищает,
пока ViewSet явно не использует его.
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Part, Operation, SeamSpec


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


class PartSearchTests(APITestCase):
    """Поиск должен возвращать только подходящие детали, не ломая права."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="global_search_test", role="technologist"
        )
        cls.part = Part.objects.create(
            number="АБВ-123", name="Корпус", note="Опытное изделие"
        )
        Part.objects.create(number="ДЕФ-456", name="Фланец")

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def test_search_by_number(self):
        response = self.client.get(reverse("part-list"), {"search": "АБВ-123"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [self.part.id])

    def test_search_by_name(self):
        response = self.client.get(reverse("part-list"), {"search": "корп"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [self.part.id])

    def test_search_terms_across_two_fields(self):
        response = self.client.get(reverse("part-list"), {"search": "Корпус АБВ-123"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [self.part.id])

    def test_search_unknown_does_not_return_all_parts(self):
        response = self.client.get(reverse("part-list"), {"search": "НЕТ-ТАКОЙ-ДЕТАЛИ"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_without_search_keeps_original_list(self):
        response = self.client.get(reverse("part-list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    def test_master_can_read_search_but_not_create(self):
        master = get_user_model().objects.create_user(
            username="search_master", role="master"
        )
        self.client.force_authenticate(user=master)
        response = self.client.get(reverse("part-list"), {"search": "АБВ-123"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [self.part.id])
        create = self.client.post(
            reverse("part-list"), {"number": "NO", "name": "Тест"}, format="json"
        )
        self.assertEqual(create.status_code, 403)


class PartDetailResponseTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="part_detail_test", role="technologist"
        )
        cls.part = Part.objects.create(number="TEST-DETAIL-01", name="Корпус")
        seam = SeamSpec.objects.create(part=cls.part, number="1")
        Operation.objects.create(part=cls.part, seam=seam, number="010", order=10)

    def test_part_detail_contains_operations_and_seams(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(reverse("part-detail", args=[self.part.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.data["operations"], list)
        self.assertIsInstance(response.data["seams"], list)
        self.assertEqual(len(response.data["operations"]), 1)
        self.assertEqual(len(response.data["seams"]), 1)

    def test_part_list_does_not_contain_nested_lists(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(reverse("part-list"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("operations", response.data[0])
