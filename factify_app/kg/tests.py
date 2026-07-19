from django.apps import apps
from django.test import SimpleTestCase

from .apps import KgConfig


class KgAppConfigTests(SimpleTestCase):
    def test_kg_app_config_name(self):
        self.assertEqual(KgConfig.name, "kg")

    def test_kg_app_is_registered(self):
        config = apps.get_app_config("kg")

        self.assertEqual(config.name, "kg")
