import csv
from django.core.management.base import BaseCommand

from datasets.models import DatasetSource, SocialMediaPost
from annotation.models import InformationLabel

from django.utils.text import slugify


def to_bool(value):
    return str(value).strip().lower() in ["true", "1", "yes"]


def label_from_value(value):
    return "misinformation" if str(value).strip() == "1" else "accurate"


class Command(BaseCommand):
    help = "Import annotated Factify CSV dataset"

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str)
        parser.add_argument(
            "--name",
            type=str,
            default="Factify Imported Dataset",
            help="Name of the dataset source",
        )


    def handle(self, *args, **options):
        csv_path = options["csv_path"]

        dataset_name = options["name"]
        
        dataset_slug = slugify(dataset_name)


        dataset_source, _ = DatasetSource.objects.get_or_create(
            name=dataset_name,
            defaults={
                "description": f"Dataset imported from {csv_path}",
                "source_type": "annotated_csv",
            },
        )


        imported_count = 0
        skipped_count = 0

        with open(csv_path, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)

            for index, row in enumerate(reader, start=1):
                post_id = row.get("post_id") or row.get("tweet_id") or f"{dataset_slug}_{index:06d}"


                post, created = SocialMediaPost.objects.get_or_create(
                    post_id=post_id,
                    defaults={
                        "dataset": dataset_source,
                        "platform": row.get("platform", "X"),
                        "post_text": row.get("text") or row.get("post_text", ""),
                        "post_type": row.get("post_type") or row.get("tweet_type", ""),
                        "domain": row.get("domain", ""),
                        "claim_type": row.get("claim_type", ""),
                        "is_misinformation": to_bool(row.get("is_misinformation")),
                        "sensitive_content": to_bool(row.get("sensitive_content")),
                        "source_type": "annotated_dataset",
                        "source_query": "factify_demo",
                    },
                )

                if created:
                    imported_count += 1
                else:
                    skipped_count += 1

                label_value = row.get("label_value", "0")
                label = label_from_value(label_value)

                InformationLabel.objects.get_or_create(
                    post=post,
                    defaults={
                        "label": label,
                        "confidence": float(row.get("annotation_confidence") or 0.0),
                        "annotator_type": "human",
                        "annotator_name": "Prototype Dataset Annotator",
                        "annotation_method": "Imported annotated CSV",
                        "annotation_notes": row.get("rationale", ""),
                    },
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {imported_count} posts. Skipped {skipped_count} existing posts."
            )
        )
