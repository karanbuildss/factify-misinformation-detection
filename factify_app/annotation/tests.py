from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import resolve, reverse

from datasets.models import DatasetSource, SocialMediaPost

from . import views
from .forms import InformationLabelForm
from .models import InformationLabel


class InformationLabelModelAndFormTests(TestCase):
    def setUp(self):
        self.dataset = DatasetSource.objects.create(name="Annotation Test Dataset")
        self.post = SocialMediaPost.objects.create(
            dataset=self.dataset,
            post_id="annotation-form-post",
            post_text="Vaccines are reviewed through clinical trials.",
        )

    def test_information_label_string_contains_post_id_and_label(self):
        label = InformationLabel.objects.create(
            post=self.post,
            label="accurate",
            confidence=0.91,
        )

        self.assertEqual(str(label), "annotation-form-post - accurate")

    def test_information_label_form_accepts_valid_data(self):
        form = InformationLabelForm(
            data={
                "label": "misinformation",
                "confidence": 0.82,
                "annotator_type": "human",
                "annotator_name": "Tester",
                "annotation_method": "Manual review",
                "annotation_notes": "Known false claim.",
            }
        )

        self.assertTrue(form.is_valid())

    def test_information_label_form_rejects_invalid_label_choice(self):
        form = InformationLabelForm(
            data={
                "label": "not-a-real-label",
                "confidence": 0.82,
                "annotator_type": "human",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("label", form.errors)


class AnnotationViewTests(TestCase):
    def setUp(self):
        self.dataset = DatasetSource.objects.create(name="Annotation View Dataset")
        self.post = SocialMediaPost.objects.create(
            dataset=self.dataset,
            post_id="annotation-view-post",
            post_text="COVID vaccines contain microchips.",
            domain="HLT",
            claim_type="MisinformationClaim",
        )
        self.staff_user = User.objects.create_user(
            username="staff-annotator",
            password="test-password",
            is_staff=True,
        )
        self.normal_user = User.objects.create_user(
            username="normal-user",
            password="test-password",
            is_staff=False,
        )

    def test_annotation_list_url_resolves_to_view(self):
        resolver = resolve(reverse("annotation_list"))

        self.assertEqual(resolver.func, views.annotation_list)

    def test_annotation_list_loads_for_public_read_only_access(self):
        response = self.client.get(reverse("annotation_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "annotation/annotation_list.html")
        self.assertContains(response, "Annotation Review")
        self.assertContains(response, "Read-only access")
        self.assertContains(response, self.post.post_id)

    def test_annotate_post_redirects_anonymous_user_to_admin_login(self):
        response = self.client.get(reverse("annotate_post", kwargs={"pk": self.post.pk}))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_annotate_post_redirects_non_staff_user_to_admin_login(self):
        self.client.login(username="normal-user", password="test-password")

        response = self.client.get(reverse("annotate_post", kwargs={"pk": self.post.pk}))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_staff_user_can_open_annotation_form_and_default_label_is_created(self):
        self.client.login(username="staff-annotator", password="test-password")

        response = self.client.get(reverse("annotate_post", kwargs={"pk": self.post.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "annotation/annotate_post.html")
        self.assertContains(response, self.post.post_text)
        self.assertTrue(InformationLabel.objects.filter(post=self.post).exists())
        self.assertEqual(self.post.information_label.label, "unverified")

    def test_staff_user_can_update_annotation(self):
        self.client.login(username="staff-annotator", password="test-password")

        response = self.client.post(
            reverse("annotate_post", kwargs={"pk": self.post.pk}),
            data={
                "label": "misinformation",
                "confidence": 0.94,
                "annotator_type": "human",
                "annotator_name": "Staff Tester",
                "annotation_method": "Manual review",
                "annotation_notes": "Known misinformation pattern.",
            },
        )

        self.assertRedirects(response, reverse("annotation_list"))
        label = InformationLabel.objects.get(post=self.post)
        self.assertEqual(label.label, "misinformation")
        self.assertEqual(label.confidence, 0.94)
        self.assertEqual(label.annotator_name, "Staff Tester")

    def test_legacy_annotate_tweet_url_resolves_to_annotate_post_view(self):
        resolver = resolve(reverse("annotate_tweet", kwargs={"pk": self.post.pk}))

        self.assertEqual(resolver.func, views.annotate_post)
