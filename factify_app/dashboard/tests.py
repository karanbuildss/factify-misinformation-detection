from django.test import TestCase
from django.urls import resolve, reverse

from annotation.models import InformationLabel
from datasets.models import DatasetSource, SocialMediaPost

from . import views


class DashboardHomeViewTests(TestCase):
    def setUp(self):
        self.dataset = DatasetSource.objects.create(
            name="Unit Test Dataset",
            description="Small dataset used by dashboard unit tests.",
        )

        self.accurate_post = SocialMediaPost.objects.create(
            dataset=self.dataset,
            post_id="dashboard-test-accurate",
            post_text="Vaccination helps reduce severe disease.",
            domain="HLT",
            claim_type="AccurateClaim",
            sensitive_content=False,
        )
        self.misinfo_post = SocialMediaPost.objects.create(
            dataset=self.dataset,
            post_id="dashboard-test-misinfo",
            post_text="Vaccines contain tracking microchips.",
            domain="HLT",
            claim_type="MisinformationClaim",
            sensitive_content=True,
        )
        self.political_post = SocialMediaPost.objects.create(
            dataset=self.dataset,
            post_id="dashboard-test-political",
            post_text="A political claim for dashboard counting.",
            domain="POL",
            claim_type="UnverifiedClaim",
            sensitive_content=False,
        )

        InformationLabel.objects.create(
            post=self.accurate_post,
            label="accurate",
            confidence=0.95,
        )
        InformationLabel.objects.create(
            post=self.misinfo_post,
            label="misinformation",
            confidence=0.90,
        )

    def test_dashboard_home_url_resolves_to_home_view(self):
        resolver = resolve(reverse("dashboard_home"))

        self.assertEqual(resolver.func, views.home)

    def test_dashboard_home_page_loads_successfully(self):
        response = self.client.get(reverse("dashboard_home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/home.html")
        self.assertContains(response, "Factify Dashboard")

    def test_dashboard_home_context_contains_correct_statistics(self):
        response = self.client.get(reverse("dashboard_home"))

        self.assertEqual(response.context["total_posts"], 3)
        self.assertEqual(response.context["total_labels"], 2)
        self.assertEqual(response.context["accurate_count"], 1)
        self.assertEqual(response.context["misinformation_count"], 1)
        self.assertEqual(response.context["sensitive_count"], 1)

        self.assertEqual(response.context["domain_counts"]["Healthcare"], 2)
        self.assertEqual(response.context["domain_counts"]["Political"], 1)
        self.assertEqual(response.context["domain_counts"]["Educational"], 0)

        self.assertEqual(response.context["claim_type_counts"]["Accurate Claim"], 1)
        self.assertEqual(response.context["claim_type_counts"]["Misinformation Claim"], 1)
        self.assertEqual(response.context["claim_type_counts"]["Unverified Claim"], 1)
        self.assertEqual(response.context["claim_type_counts"]["Satirical Claim"], 0)
