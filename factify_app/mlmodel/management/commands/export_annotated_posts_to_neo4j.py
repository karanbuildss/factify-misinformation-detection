import os

from django.core.management.base import BaseCommand
from neo4j import GraphDatabase

from annotation.models import InformationLabel
from mlmodel.claim_evidence import detect_claim_evidence


DOMAIN_MAP = {
    "HLT": "Healthcare",
    "HEA": "Healthcare",
    "MED": "Healthcare",
    "HEALTH": "Healthcare",
    "HEALTHCARE": "Healthcare",
    "POL": "Political",
    "POLITICAL": "Political",
    "EDU": "Education",
    "EDUCATION": "Education",
    "COLLEGE": "Education",
    "GEN": "General",
    "GENERAL": "General",
}


ENTITY_KEYWORDS = {
    "COVID-19": ["covid", "covid-19", "coronavirus", "pandemic"],
    "Vaccine": ["vaccine", "vaccines", "vaccination", "booster", "shot"],
    "World Health Organization": ["world health organization", "who"],
    "FDA": ["fda", "food and drug administration"],
    "Government": ["government", "state", "federal"],
    "Election": ["election", "vote", "voting", "ballot"],
    "Education": ["school", "college", "university", "student", "exam"],
    "5G": ["5g"],
    "DNA": ["dna", "genetic", "gene"],
    "Microchip": ["microchip", "microchips", "tracking chip"],
    "Clinical Trial": ["clinical trial", "clinical trials"],
}


class Command(BaseCommand):
    help = "Export imported annotated dataset posts to Neo4j for GAT training"

    def add_arguments(self, parser):
        parser.add_argument(
            "--max-per-label",
            type=int,
            default=3000,
            help="Maximum accurate/misinformation rows to export per label",
        )
        parser.add_argument(
            "--include-unverified",
            action="store_true",
            help="Also export unverified rows as graph context nodes",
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

        labels = ["accurate", "misinformation"]
        if options["include_unverified"]:
            labels.append("unverified")

        selected_labels = []
        for label_name in labels:
            queryset = (
                InformationLabel.objects
                .select_related("post", "post__dataset")
                .filter(label=label_name)
                .exclude(post__post_text="")
            )

            if options["max_per_label"]:
                queryset = queryset.order_by("?")[: options["max_per_label"]]

            selected = list(queryset)
            selected_labels.extend(selected)
            self.stdout.write(f"{label_name}: selected {len(selected)}")

        driver = GraphDatabase.driver(uri, auth=(username, password))
        exported_count = 0

        try:
            with driver.session() as session:
                self.create_constraints(session)

                for label in selected_labels:
                    session.execute_write(self.export_label_tx, label)
                    exported_count += 1
        finally:
            driver.close()

        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {exported_count} annotated posts to Neo4j."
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
            CREATE CONSTRAINT factify_entity_name IF NOT EXISTS
            FOR (e:Entity)
            REQUIRE e.name IS UNIQUE
            """,
            """
            CREATE CONSTRAINT factify_claim_evidence_id IF NOT EXISTS
            FOR (ce:ClaimEvidence)
            REQUIRE ce.record_id IS UNIQUE
            """,
        ]

        for query in constraints:
            session.run(query)

    @staticmethod
    def normalize_domain(raw_domain):
        key = (raw_domain or "").strip().upper()
        return DOMAIN_MAP.get(key, "General")

    @staticmethod
    def extract_entities(text):
        lower_text = text.lower()
        entities = []

        for entity_name, keywords in ENTITY_KEYWORDS.items():
            if any(keyword in lower_text for keyword in keywords):
                entities.append(
                    {
                        "name": entity_name,
                        "type": "Entity",
                    }
                )

        return entities

    @classmethod
    def export_label_tx(cls, tx, label):
        post = label.post
        record_id = f"dataset:{post.post_id}"
        text = post.post_text
        domain_name = cls.normalize_domain(post.domain)
        claim_text = " ".join(text.split())
        claim_evidence = detect_claim_evidence(text)
        claim_evidence_label = claim_evidence.get("label", "")
        claim_evidence_score = claim_evidence.get("score", 0.0)
        label_name = (
            "MisinformationLabel"
            if label.label == "misinformation"
            else "AccurateLabel"
            if label.label == "accurate"
            else "UnverifiedLabel"
        )
        dataset_name = post.dataset.name if post.dataset else "Imported Dataset"

        tx.run(
            """
            MERGE (post:SocialMediaPost {record_id: $record_id})
            SET post.text = $text,
                post.platform = $platform,
                post.post_id = $post_id,
                post.source = "annotated_dataset",
                post.dataset_name = $dataset_name,
                post.created_at = $created_at

            MERGE (claim:Claim {record_id: $record_id})
            SET claim.text = $claim_text,
                claim.claim_type = $claim_type

            MERGE (domain:Domain {name: $domain_name})

            MERGE (label:InformationLabel {record_id: $record_id})
            SET label.name = $label_name,
                label.value = $label,
                label.final_label = $label,
                label.annotation_confidence = $confidence,
                label.annotation_method = $annotation_method,
                label.claim_evidence_score = $claim_evidence_score,
                label.claim_evidence_label = $claim_evidence_label

            MERGE (claimEvidence:ClaimEvidence {record_id: $record_id})
            SET claimEvidence.matched = $claim_evidence_matched,
                claimEvidence.theme = $claim_evidence_theme,
                claimEvidence.label = $claim_evidence_label,
                claimEvidence.score = $claim_evidence_score,
                claimEvidence.explanation = $claim_evidence_explanation

            MERGE (post)-[:HAS_CLAIM]->(claim)
            MERGE (post)-[:BELONGS_TO_DOMAIN]->(domain)
            MERGE (post)-[:HAS_INFORMATION_LABEL]->(label)
            MERGE (claim)-[:HAS_CLAIM_EVIDENCE]->(claimEvidence)
            """,
            record_id=record_id,
            text=text,
            platform=post.platform or "Dataset",
            post_id=post.post_id,
            dataset_name=dataset_name,
            created_at=post.created_at.isoformat(),
            claim_text=claim_text,
            claim_type=post.claim_type,
            domain_name=domain_name,
            label_name=label_name,
            label=label.label,
            confidence=label.confidence,
            annotation_method=label.annotation_method,
            claim_evidence_matched=claim_evidence.get("matched", False),
            claim_evidence_theme=claim_evidence.get("theme", ""),
            claim_evidence_label=claim_evidence_label,
            claim_evidence_score=claim_evidence_score,
            claim_evidence_explanation=claim_evidence.get("explanation", ""),
        )

        for entity in cls.extract_entities(text):
            tx.run(
                """
                MATCH (post:SocialMediaPost {record_id: $record_id})
                MERGE (entity:Entity {name: $entity_name})
                SET entity.type = $entity_type
                MERGE (post)-[:MENTIONS_ENTITY]->(entity)
                """,
                record_id=record_id,
                entity_name=entity["name"],
                entity_type=entity["type"],
            )
