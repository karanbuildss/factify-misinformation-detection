import json
import os

from django.core.management.base import BaseCommand
from neo4j import GraphDatabase

from mlmodel.models import PredictionRecord


class Command(BaseCommand):
    help = "Export saved Factify prediction records to Neo4j knowledge graph"

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Maximum number of latest prediction records to export",
        )

    def handle(self, *args, **options):
        uri = os.getenv("NEO4J_URI")
        username = os.getenv("NEO4J_USERNAME")
        password = os.getenv("NEO4J_PASSWORD")

        if not uri or not username or not password:
            self.stderr.write(
                "Missing Neo4j environment variables. "
                "Set NEO4J_URI, NEO4J_USERNAME, and NEO4J_PASSWORD."
            )
            return

        limit = options["limit"]

        records = PredictionRecord.objects.order_by("-created_at")

        if limit:
            records = records[:limit]

        driver = GraphDatabase.driver(
            uri,
            auth=(username, password),
        )

        exported_count = 0

        try:
            with driver.session() as session:
                self.create_constraints(session)

                for record in records:
                    self.export_record(session, record)
                    exported_count += 1

        finally:
            driver.close()

        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {exported_count} prediction records to Neo4j."
            )
        )

    def create_constraints(self, session):
        constraints = [
            """
            CREATE CONSTRAINT factify_post_id IF NOT EXISTS
            FOR (p:SocialMediaPost)
            REQUIRE p.record_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_claim_id IF NOT EXISTS
            FOR (c:Claim)
            REQUIRE c.record_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_label_id IF NOT EXISTS
            FOR (l:InformationLabel)
            REQUIRE l.record_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_domain_name IF NOT EXISTS
            FOR (d:Domain)
            REQUIRE d.name IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_model_name IF NOT EXISTS
            FOR (m:MLModel)
            REQUIRE m.name IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_explanation_id IF NOT EXISTS
            FOR (x:XAIExplanation)
            REQUIRE x.record_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_fusion_id IF NOT EXISTS
            FOR (f:HybridFusion)
            REQUIRE f.record_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_entity_name IF NOT EXISTS
            FOR (e:Entity)
            REQUIRE e.name IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_claim_evidence_id IF NOT EXISTS
            FOR (ce:ClaimEvidence)
            REQUIRE ce.record_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_external_evidence_id IF NOT EXISTS
            FOR (ee:ExternalEvidence)
            REQUIRE ee.record_id IS UNIQUE
            """,
        ]

        for query in constraints:
            session.run(query)

    def export_record(self, session, record):
        session.execute_write(self._export_record_tx, record)

    @staticmethod
    def _export_record_tx(tx, record):
        label_name = (
            "MisinformationLabel"
            if record.final_label == "misinformation"
            else "AccurateLabel"
        )

        domain_name = record.detected_domain or "General"

        tx.run(
            """
            MERGE (post:SocialMediaPost {record_id: $record_id})
            SET post.text = $text,
                post.platform = "UserInput",
                post.created_at = $created_at

            MERGE (claim:Claim {record_id: $record_id})
            SET claim.text = $claim_text

            MERGE (domain:Domain {name: $domain_name})

            MERGE (label:InformationLabel {record_id: $record_id})
            SET label.name = $label_name,
                label.value = $final_label,
                label.bert_label = $predicted_label,
                label.bert_confidence = $confidence,
                label.bert_accurate_probability = $accurate_probability,
                label.bert_misinformation_probability = $misinformation_probability,
                label.graph_score = $graph_score,
                label.claim_evidence_score = $claim_evidence_score,
                label.claim_evidence_label = $claim_evidence_label,
                label.hybrid_score = $hybrid_score,
                label.final_label = $final_label,
                label.graph_embedding = $graph_embedding

            MERGE (fusion:HybridFusion {record_id: $record_id})
            SET fusion.text_embedding_source = "BERT_CLS",
                fusion.graph_embedding_source = "Neo4jGraphContext",
                fusion.bert_misinformation_probability = $misinformation_probability,
                fusion.claim_evidence_score = $claim_evidence_score,
                fusion.claim_evidence_label = $claim_evidence_label,
                fusion.claim_evidence_theme = $claim_evidence_theme,
                fusion.external_evidence_score = $external_evidence_score,
                fusion.external_evidence_stance = $external_evidence_stance,
                fusion.graph_score = $graph_score,
                fusion.gat_probability = $gat_probability,
                fusion.gat_label = $gat_label,
                fusion.hybrid_score = $hybrid_score,
                fusion.final_label = $final_label,
                fusion.graph_embedding = $graph_embedding,
                fusion.fusion_method = $fusion_method,
                fusion.attention_weights_json = $attention_weights_json

            MERGE (model:MLModel {name: $model_name})
            SET model.type = "BERT",
                model.task = "Misinformation Classification"

            MERGE (xai:XAIExplanation {record_id: $record_id})
            SET xai.method = $xai_method,
                xai.lime_explanation = $lime_explanation

            MERGE (claimEvidence:ClaimEvidence {record_id: $record_id})
            SET claimEvidence.matched = $claim_evidence_matched,
                claimEvidence.theme = $claim_evidence_theme,
                claimEvidence.label = $claim_evidence_label,
                claimEvidence.score = $claim_evidence_score,
                claimEvidence.explanation = $claim_evidence_explanation

            MERGE (externalEvidence:ExternalEvidence {record_id: $record_id})
            SET externalEvidence.available = $external_evidence_available,
                externalEvidence.stance = $external_evidence_stance,
                externalEvidence.score = $external_evidence_score,
                externalEvidence.summary = $external_evidence_summary,
                externalEvidence.sources_json = $external_evidence_sources_json

            MERGE (post)-[:HAS_CLAIM]->(claim)
            MERGE (post)-[:BELONGS_TO_DOMAIN]->(domain)
            MERGE (post)-[:HAS_INFORMATION_LABEL]->(label)
            MERGE (claim)-[:HAS_CLAIM_EVIDENCE]->(claimEvidence)
            MERGE (claim)-[:CHECKED_AGAINST]->(externalEvidence)
            MERGE (label)-[:GENERATED_BY]->(model)
            MERGE (label)-[:HAS_FUSION_DECISION]->(fusion)
            MERGE (fusion)-[:USES_CLAIM_EVIDENCE]->(claimEvidence)
            MERGE (fusion)-[:USES_EXTERNAL_EVIDENCE]->(externalEvidence)
            MERGE (fusion)-[:USES_TEXT_MODEL]->(model)
            MERGE (model)-[:EXPLAINED_BY]->(xai)
            """,
            record_id=record.id,
            text=record.input_text,
            claim_text=record.claim_text,
            domain_name=domain_name,
            label_name=label_name,
            predicted_label=record.predicted_label,
            confidence=record.confidence,
            accurate_probability=record.accurate_probability,
            misinformation_probability=record.misinformation_probability,
            claim_evidence_matched=record.claim_evidence.get("matched", False),
            claim_evidence_theme=record.claim_evidence.get("theme", ""),
            claim_evidence_label=record.claim_evidence_label,
            claim_evidence_score=record.claim_evidence_score,
            claim_evidence_explanation=record.claim_evidence.get("explanation", ""),
            external_evidence_available=record.external_evidence.get("available", False),
            external_evidence_stance=record.external_evidence_stance,
            external_evidence_score=record.external_evidence_score,
            external_evidence_summary=record.external_evidence.get("summary", ""),
            external_evidence_sources_json=json.dumps(record.external_evidence.get("sources", [])),
            graph_score=record.graph_score,
            gat_probability=record.gat_probability,
            gat_label=record.gat_label,
            hybrid_score=record.hybrid_score,
            final_label=record.final_label,
            fusion_method=record.fusion_method,
            attention_weights_json=json.dumps(record.attention_weights),
            graph_embedding=record.graph_embedding,
            model_name=record.model_name,
            xai_method=record.xai_method,
            lime_explanation=json.dumps(record.lime_explanation),
            created_at=record.created_at.isoformat(),
        )

        for entity in record.extracted_entities:
            tx.run(
                """
                MATCH (post:SocialMediaPost {record_id: $record_id})
                MERGE (entity:Entity {name: $entity_name})
                SET entity.type = $entity_type
                MERGE (post)-[:MENTIONS_ENTITY]->(entity)
                """,
                record_id=record.id,
                entity_name=entity.get("name"),
                entity_type=entity.get("type", "Entity"),
            )
