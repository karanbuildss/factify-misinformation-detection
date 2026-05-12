from django.core.management.base import BaseCommand

from mlmodel.claim_evidence import detect_claim_evidence
from mlmodel.fusion import run_hybrid_fusion
from mlmodel.models import PredictionRecord


class Command(BaseCommand):
    help = "Update graph score, hybrid score, and final label for saved predictions"

    def add_arguments(self, parser):
        parser.add_argument(
            "--only-missing",
            action="store_true",
            help="Only update records where hybrid_score is missing",
        )

    def handle(self, *args, **options):
        only_missing = options["only_missing"]

        records = PredictionRecord.objects.all().order_by("created_at")

        if only_missing:
            records = records.filter(hybrid_score__isnull=True)

        updated_count = 0

        for record in records:
            claim_evidence = detect_claim_evidence(record.input_text)

            fusion_result = run_hybrid_fusion(
                text=record.input_text,
                bert_misinformation_probability=record.misinformation_probability,
                domain=record.detected_domain,
                entities=record.extracted_entities,
                lime_explanation=record.lime_explanation,
                claim_evidence=claim_evidence,
            )

            record.claim_evidence = claim_evidence
            record.claim_evidence_score = claim_evidence.get("score", 0.0)
            record.claim_evidence_label = claim_evidence.get("label", "")
            record.graph_score = fusion_result["graph_score"]
            record.hybrid_score = fusion_result["hybrid_score"]
            record.final_label = fusion_result["final_label"]
            record.save(
                update_fields=[
                    "claim_evidence",
                    "claim_evidence_score",
                    "claim_evidence_label",
                    "graph_score",
                    "hybrid_score",
                    "final_label",
                ]
            )

            updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Updated hybrid scores for {updated_count} prediction records."
            )
        )
