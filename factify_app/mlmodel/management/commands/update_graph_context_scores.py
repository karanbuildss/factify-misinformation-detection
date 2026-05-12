from django.core.management.base import BaseCommand

from mlmodel.claim_evidence import detect_claim_evidence
from mlmodel.fusion import run_hybrid_fusion
from mlmodel.graph_features import build_graph_context
from mlmodel.models import PredictionRecord


class Command(BaseCommand):
    help = "Update prediction fusion scores using Neo4j graph context"

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Maximum number of latest records to update",
        )

    def handle(self, *args, **options):
        limit = options["limit"]

        records = PredictionRecord.objects.order_by("-created_at")

        if limit:
            records = records[:limit]

        updated_count = 0

        for record in records:
            claim_evidence = record.claim_evidence or detect_claim_evidence(record.input_text)

            graph_context = build_graph_context(
                domain=record.detected_domain,
                entities=record.extracted_entities,
            )

            fusion_result = run_hybrid_fusion(
                text=record.input_text,
                bert_misinformation_probability=record.misinformation_probability,
                domain=record.detected_domain,
                entities=record.extracted_entities,
                lime_explanation=record.lime_explanation,
                graph_context=graph_context,
                claim_evidence=claim_evidence,
            )

            record.claim_evidence = claim_evidence
            record.claim_evidence_score = claim_evidence.get("score", 0.0)
            record.claim_evidence_label = claim_evidence.get("label", "")
            record.graph_score = fusion_result["graph_score"]
            record.hybrid_score = fusion_result["hybrid_score"]
            record.final_label = fusion_result["final_label"]
            record.graph_embedding = [
                graph_context.get("domain_misinformation_ratio", 0.0),
                graph_context.get("graph_context_score", 0.0),
            ]
            record.save(
                update_fields=[
                    "claim_evidence",
                    "claim_evidence_score",
                    "claim_evidence_label",
                    "graph_score",
                    "hybrid_score",
                    "final_label",
                    "graph_embedding",
                ]
            )

            updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Updated {updated_count} records using Neo4j graph context."
            )
        )
