import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.urls import resolve, reverse

from annotation.models import InformationLabel

from . import views
from .models import DatasetSource, SocialMediaPost


class DatasetModelTests(TestCase):
    def test_dataset_source_string_returns_name(self):
        dataset = DatasetSource.objects.create(name="Healthcare Dataset")

        self.assertEqual(str(dataset), "Healthcare Dataset")

    def test_social_media_post_string_contains_author_and_text_preview(self):
        post = SocialMediaPost.objects.create(
            post_id="model-test-post",
            author_username="fact_user",
            post_text="This is a sample social media post for model testing.",
        )

        self.assertIn("fact_user", str(post))
        self.assertIn("This is a sample social media post", str(post))


class DatasetViewTests(TestCase):
    def setUp(self):
        self.dataset = DatasetSource.objects.create(
            name="Dataset View Test Source",
            description="Dataset used by datasets app unit tests.",
        )
        self.post = SocialMediaPost.objects.create(
            dataset=self.dataset,
            post_id="dataset-view-post-001",
            platform="X",
            author_username="health_author",
            author_display_name="Health Author",
            post_text="The World Health Organization recommends vaccination to reduce severe disease.",
            post_type="SocialMediaPost",
            domain="HLT",
            claim_type="AccurateClaim",
            sensitive_content=False,
            source_type="unit_test",
            source_query="vaccination",
        )
        InformationLabel.objects.create(
            post=self.post,
            label="accurate",
            confidence=0.97,
            annotator_name="Unit Tester",
            annotation_method="manual",
            annotation_notes="Supported by public health guidance.",
        )

    def test_post_list_url_resolves_to_post_list_view(self):
        resolver = resolve(reverse("post_list"))

        self.assertEqual(resolver.func, views.post_list)

    def test_legacy_tweet_list_url_resolves_to_post_list_view(self):
        resolver = resolve(reverse("tweet_list"))

        self.assertEqual(resolver.func, views.post_list)

    def test_post_list_page_loads_posts(self):
        response = self.client.get(reverse("post_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "datasets/post_list.html")
        self.assertContains(response, "Social Media Posts")
        self.assertContains(response, self.post.post_id)
        self.assertContains(response, "accurate")
        self.assertEqual(list(response.context["posts"]), [self.post])

    def test_post_list_paginates_posts_by_25(self):
        extra_posts = [
            SocialMediaPost(
                dataset=self.dataset,
                post_id=f"dataset-page-post-{index:03d}",
                post_text=f"Pagination test post {index}",
            )
            for index in range(30)
        ]
        SocialMediaPost.objects.bulk_create(extra_posts)

        response = self.client.get(reverse("post_list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["posts"]), 25)
        self.assertTrue(response.context["page_obj"].has_next())

    def test_post_detail_page_loads_post_and_annotation(self):
        response = self.client.get(reverse("post_detail", kwargs={"pk": self.post.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "datasets/post_detail.html")
        self.assertContains(response, self.post.post_id)
        self.assertContains(response, self.post.post_text)
        self.assertContains(response, "Unit Tester")
        self.assertEqual(response.context["post"], self.post)

    def test_legacy_tweet_detail_url_resolves_to_post_detail_view(self):
        resolver = resolve(reverse("tweet_detail", kwargs={"pk": self.post.pk}))

        self.assertEqual(resolver.func, views.post_detail)

    def test_post_detail_returns_404_for_missing_post(self):
        response = self.client.get(reverse("post_detail", kwargs={"pk": 999999}))

        self.assertEqual(response.status_code, 404)


class ImportAnnotatedDatasetCommandTests(TestCase):
    def write_csv(self, directory, content):
        csv_path = Path(directory) / "unit_import_dataset.csv"
        csv_path.write_text(content, encoding="utf-8")
        return csv_path

    def test_import_annotated_dataset_creates_posts_and_labels(self):
        csv_content = (
            "post_id,text,label_value,annotation_confidence,domain,claim_type,"
            "is_misinformation,sensitive_content,rationale\n"
            "import-post-1,WHO recommends vaccination,0,0.91,HLT,"
            "AccurateClaim,false,false,Trusted health guidance\n"
            "import-post-2,COVID vaccines contain microchips,1,0.95,HLT,"
            "MisinformationClaim,true,true,Known false claim\n"
        )

        with tempfile.TemporaryDirectory() as directory:
            csv_path = self.write_csv(directory, csv_content)
            output = StringIO()

            call_command(
                "import_annotated_dataset",
                str(csv_path),
                name="Unit Import Dataset",
                stdout=output,
            )

        self.assertEqual(DatasetSource.objects.count(), 1)
        self.assertEqual(SocialMediaPost.objects.count(), 2)
        self.assertEqual(InformationLabel.objects.count(), 2)

        accurate_post = SocialMediaPost.objects.get(post_id="import-post-1")
        misinfo_post = SocialMediaPost.objects.get(post_id="import-post-2")

        self.assertEqual(accurate_post.information_label.label, "accurate")
        self.assertEqual(misinfo_post.information_label.label, "misinformation")
        self.assertTrue(misinfo_post.is_misinformation)
        self.assertTrue(misinfo_post.sensitive_content)
        self.assertIn("Imported 2 posts", output.getvalue())

    def test_import_annotated_dataset_skips_existing_posts(self):
        DatasetSource.objects.create(name="Unit Import Dataset")
        SocialMediaPost.objects.create(
            post_id="existing-post",
            post_text="Already imported post.",
        )

        csv_content = (
            "post_id,text,label_value,annotation_confidence,domain,claim_type\n"
            "existing-post,Already imported post,1,0.88,HLT,MisinformationClaim\n"
        )

        with tempfile.TemporaryDirectory() as directory:
            csv_path = self.write_csv(directory, csv_content)
            output = StringIO()

            call_command(
                "import_annotated_dataset",
                str(csv_path),
                name="Unit Import Dataset",
                stdout=output,
            )

        self.assertEqual(SocialMediaPost.objects.count(), 1)
        self.assertEqual(InformationLabel.objects.count(), 1)
        self.assertIn("Skipped 1 existing posts", output.getvalue())
