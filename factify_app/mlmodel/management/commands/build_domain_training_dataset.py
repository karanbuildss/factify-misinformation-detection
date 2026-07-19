import csv
import json
import os
import random
from collections import defaultdict

from django.conf import settings
from django.core.management.base import BaseCommand


CATEGORY_TO_DOMAIN = {
    "POLITICS": "Political",
    "WELLNESS": "Healthcare",
    "HEALTHY LIVING": "Healthcare",
    "EDUCATION": "Education",
    "COLLEGE": "Education",
    "BUSINESS": "General",
    "SCIENCE": "General",
    "TECH": "General",
    "SPORTS": "General",
    "ENTERTAINMENT": "General",
    "TRAVEL": "General",
    "FOOD & DRINK": "General",
    "STYLE & BEAUTY": "General",
    "HOME & LIVING": "General",
    "COMEDY": "General",
}


class Command(BaseCommand):
    help = "Build a balanced domain training CSV from News_Category_Dataset_v3.json"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            default=os.path.join(settings.BASE_DIR.parent, "News_Category_Dataset_v3.json"),
            help="Path to News_Category_Dataset_v3.json",
        )
        parser.add_argument(
            "--output",
            default=os.path.join(
                settings.BASE_DIR,
                "mlmodel",
                "domain_data",
                "domain_training_dataset.csv",
            ),
            help="Output CSV path",
        )
        parser.add_argument(
            "--samples-per-domain",
            type=int,
            default=2000,
            help="Maximum samples to keep per mapped domain",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=42,
        )

    def handle(self, *args, **options):
        source_path = options["source"]
        output_path = options["output"]
        samples_per_domain = options["samples_per_domain"]
        random.seed(options["seed"])

        if not os.path.exists(source_path):
            self.stderr.write(f"Source dataset not found: {source_path}")
            return

        grouped_rows = defaultdict(list)
        skipped_count = 0

        with open(source_path, encoding="utf-8") as source_file:
            for line in source_file:
                row = json.loads(line)
                category = (row.get("category") or "").strip()
                domain = CATEGORY_TO_DOMAIN.get(category)

                if not domain:
                    skipped_count += 1
                    continue

                headline = (row.get("headline") or "").strip()
                short_description = (row.get("short_description") or "").strip()
                text = f"{headline}. {short_description}".strip()

                if len(text) < 20:
                    skipped_count += 1
                    continue

                grouped_rows[domain].append(
                    {
                        "text": text,
                        "domain": domain,
                        "source_category": category,
                    }
                )

        selected_rows = []
        for domain, rows in grouped_rows.items():
            random.shuffle(rows)
            keep_count = min(samples_per_domain, len(rows))
            selected_rows.extend(rows[:keep_count])
            self.stdout.write(f"{domain}: selected {keep_count} of {len(rows)}")

        random.shuffle(selected_rows)

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(output_path, "w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(
                output_file,
                fieldnames=["text", "domain", "source_category"],
            )
            writer.writeheader()
            writer.writerows(selected_rows)

        self.stdout.write(f"Skipped rows: {skipped_count}")
        self.stdout.write(
            self.style.SUCCESS(
                f"Wrote {len(selected_rows)} rows to {output_path}"
            )
        )
