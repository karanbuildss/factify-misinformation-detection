import json
import os

from django.conf import settings
from django.core.management.base import BaseCommand

from mlmodel.graph_features import get_neo4j_driver


NODE_TYPE_INDEX = {
    "SocialMediaPost": 0,
    "Claim": 1,
    "Domain": 2,
    "InformationLabel": 3,
    "MLModel": 4,
    "XAIExplanation": 5,
    "HybridFusion": 6,
    "Entity": 7,
    "ClaimEvidence": 8,
    "ExternalEvidence": 9,
    "Unknown": 10,
}

EDGE_TYPE_INDEX = {
    "HAS_CLAIM": 0,
    "BELONGS_TO_DOMAIN": 1,
    "HAS_INFORMATION_LABEL": 2,
    "GENERATED_BY": 3,
    "EXPLAINED_BY": 4,
    "MENTIONS_ENTITY": 5,
    "HAS_FUSION_DECISION": 6,
    "USES_TEXT_MODEL": 7,
    "HAS_CLAIM_EVIDENCE": 8,
    "USES_CLAIM_EVIDENCE": 9,
    "CHECKED_AGAINST": 10,
    "USES_EXTERNAL_EVIDENCE": 11,
    "PREDICTS_INITIAL_LABEL": 12,
    "HAS_FINAL_LABEL": 13,
    "Unknown": 14,
}

LABEL_TO_ID = {
    "accurate": 0,
    "misinformation": 1,
    "unverified": 2,
}


class Command(BaseCommand):
    help = "Export Neo4j Factify KG into JSON files for future GAT training"

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            type=str,
            default=None,
            help="Output folder for graph JSON files",
        )
        parser.add_argument(
            "--pretty",
            action="store_true",
            help="Write indented JSON. Default is compact JSON for faster large graph export.",
        )

    def handle(self, *args, **options):
        output_dir = options["output_dir"] or os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "graph_data",
        )
        os.makedirs(output_dir, exist_ok=True)

        driver = get_neo4j_driver()

        try:
            with driver.session() as session:
                nodes = self.fetch_nodes(session)
                edges = self.fetch_edges(session)
        finally:
            driver.close()

        node_id_to_index = {
            node["neo4j_id"]: index
            for index, node in enumerate(nodes)
        }

        features = [
            self.build_node_features(node)
            for node in nodes
        ]

        edge_index = []
        edge_features = []

        for edge in edges:
            source_index = node_id_to_index.get(edge["source_id"])
            target_index = node_id_to_index.get(edge["target_id"])

            if source_index is None or target_index is None:
                continue

            edge_index.append([source_index, target_index])
            edge_features.append(
                self.build_edge_features(edge)
            )

        labels = self.build_post_labels(nodes, node_id_to_index)

        files = {
            "nodes.json": nodes,
            "edges.json": edges,
            "features.json": features,
            "edge_index.json": edge_index,
            "edge_features.json": edge_features,
            "labels.json": labels,
            "metadata.json": {
                "node_type_index": NODE_TYPE_INDEX,
                "edge_type_index": EDGE_TYPE_INDEX,
                "label_to_id": LABEL_TO_ID,
                "node_count": len(nodes),
                "edge_count": len(edge_index),
                "labeled_post_count": len(labels),
            },
        }

        for filename, data in files.items():
            path = os.path.join(output_dir, filename)
            with open(path, "w", encoding="utf-8") as output_file:
                if options["pretty"]:
                    json.dump(data, output_file, indent=2)
                else:
                    json.dump(data, output_file, separators=(",", ":"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {len(nodes)} nodes, {len(edge_index)} edges, "
                f"and {len(labels)} labeled posts to {output_dir}"
            )
        )

    def fetch_nodes(self, session):
        result = session.run(
            """
            MATCH (n)
            RETURN
                elementId(n) AS neo4j_id,
                labels(n) AS labels,
                properties(n) AS properties
            ORDER BY elementId(n)
            """
        )

        nodes = []
        for row in result:
            labels = list(row["labels"])
            node_type = self.get_primary_node_type(labels)
            properties = dict(row["properties"])

            nodes.append(
                {
                    "neo4j_id": row["neo4j_id"],
                    "node_type": node_type,
                    "labels": labels,
                    "properties": properties,
                }
            )

        return nodes

    def fetch_edges(self, session):
        result = session.run(
            """
            MATCH (source)-[r]->(target)
            RETURN
                elementId(source) AS source_id,
                elementId(target) AS target_id,
                type(r) AS relationship_type,
                properties(r) AS properties
            ORDER BY elementId(source), elementId(target)
            """
        )

        edges = []
        for row in result:
            edges.append(
                {
                    "source_id": row["source_id"],
                    "target_id": row["target_id"],
                    "relationship_type": row["relationship_type"],
                    "properties": dict(row["properties"]),
                }
            )

        return edges

    def get_primary_node_type(self, labels):
        for label in labels:
            if label in NODE_TYPE_INDEX:
                return label

        return "Unknown"

    def build_node_features(self, node):
        properties = node["properties"]
        node_type = node["node_type"]
        node_type_id = NODE_TYPE_INDEX.get(
            node_type,
            NODE_TYPE_INDEX["Unknown"],
        )

        type_features = [
            1.0 if node_type_id == index else 0.0
            for index in range(len(NODE_TYPE_INDEX))
        ]

        numeric_features = [
            float(properties.get("bert_misinformation_probability", 0.0) or 0.0),
            float(properties.get("graph_score", 0.0) or 0.0),
            float(properties.get("claim_evidence_score", 0.0) or properties.get("score", 0.0) or 0.0),
            float(properties.get("hybrid_score", 0.0) or 0.0),
            1.0 if properties.get("final_label") == "misinformation" else 0.0,
            1.0 if properties.get("value") == "misinformation" else 0.0,
            1.0 if properties.get("claim_evidence_label") == "misinformation" else 0.0,
            1.0 if properties.get("label") == "misinformation" else 0.0,
        ]

        graph_embedding = properties.get("graph_embedding") or []
        graph_embedding = [
            float(value)
            for value in graph_embedding[:2]
        ]
        while len(graph_embedding) < 2:
            graph_embedding.append(0.0)

        return type_features + numeric_features + graph_embedding

    def build_edge_features(self, edge):
        edge_type = edge["relationship_type"]
        edge_type_id = EDGE_TYPE_INDEX.get(
            edge_type,
            EDGE_TYPE_INDEX["Unknown"],
        )

        return [
            1.0 if edge_type_id == index else 0.0
            for index in range(len(EDGE_TYPE_INDEX))
        ]

    def build_post_labels(self, nodes, node_id_to_index):
        labels = []

        for node in nodes:
            if node["node_type"] != "SocialMediaPost":
                continue

            record_id = node["properties"].get("record_id")
            final_label = self.find_final_label_for_record(nodes, record_id)

            if not final_label:
                continue

            labels.append(
                {
                    "node_index": node_id_to_index[node["neo4j_id"]],
                    "record_id": record_id,
                    "label": final_label,
                    "label_id": LABEL_TO_ID.get(final_label, 2),
                }
            )

        return labels

    def find_final_label_for_record(self, nodes, record_id):
        for node in nodes:
            if node["node_type"] != "InformationLabel":
                continue

            if node["properties"].get("record_id") == record_id:
                return node["properties"].get("final_label") or node["properties"].get("value")

        return None
