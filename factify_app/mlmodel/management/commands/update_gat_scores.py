import json
import os

import torch
from django.conf import settings
from django.core.management.base import BaseCommand
from torch.nn import functional as F

from mlmodel.claim_evidence import detect_claim_evidence
from mlmodel.fusion import run_hybrid_fusion
from mlmodel.gat import FactifyGAT
from mlmodel.models import PredictionRecord


ID_TO_LABEL = {
    0: "accurate",
    1: "misinformation",
}


class Command(BaseCommand):
    help = "Update PredictionRecord rows with GAT probabilities from graph_data"

    def add_arguments(self, parser):
        parser.add_argument("--graph-data-dir", type=str, default=None)
        parser.add_argument("--model-path", type=str, default=None)

    def handle(self, *args, **options):
        graph_data_dir = options["graph_data_dir"] or os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "graph_data",
        )
        model_path = options["model_path"] or os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "saved_models",
            "gat_factify",
            "gat_model.pt",
        )

        if not os.path.exists(model_path):
            self.stderr.write(
                "Saved GAT model not found. Run train_gat_model first."
            )
            return

        features, edge_index, labels = self.load_graph_data(graph_data_dir)
        checkpoint = torch.load(model_path, map_location="cpu")
        expected_input_dim = checkpoint["input_dim"]
        actual_input_dim = features.size(1)

        if actual_input_dim != expected_input_dim:
            self.stderr.write(
                self.style.ERROR(
                    "GAT model and graph feature dimensions do not match. "
                    f"Current graph has {actual_input_dim} features, but the saved "
                    f"GAT model expects {expected_input_dim}. "
                    "Run export_gat_graph_dataset, then retrain train_gat_model, "
                    "then run update_gat_scores again."
                )
            )
            return

        model = FactifyGAT(
            input_dim=expected_input_dim,
            hidden_dim=checkpoint["hidden_dim"],
            output_dim=checkpoint["output_dim"],
        )
        model.load_state_dict(checkpoint["model_state_dict"])
        model.eval()

        with torch.no_grad():
            logits = model(features, edge_index)
            probabilities = F.softmax(logits, dim=1)

        updated_count = 0

        for item in labels:
            record_id = item.get("record_id")
            node_index = item.get("node_index")

            if record_id is None or node_index is None:
                continue

            try:
                record_id = int(record_id)
            except (TypeError, ValueError):
                continue

            try:
                record = PredictionRecord.objects.get(id=record_id)
            except PredictionRecord.DoesNotExist:
                continue

            gat_misinfo_probability = probabilities[node_index][1].item()
            gat_label_id = torch.argmax(probabilities[node_index]).item()
            gat_label = ID_TO_LABEL.get(gat_label_id, "unverified")
            claim_evidence = record.claim_evidence or detect_claim_evidence(record.input_text)

            fusion_result = run_hybrid_fusion(
                text=record.input_text,
                bert_misinformation_probability=record.misinformation_probability,
                domain=record.detected_domain,
                entities=record.extracted_entities,
                lime_explanation=record.lime_explanation,
                gat_probability=gat_misinfo_probability,
                claim_evidence=claim_evidence,
            )

            record.claim_evidence = claim_evidence
            record.claim_evidence_score = claim_evidence.get("score", 0.0)
            record.claim_evidence_label = claim_evidence.get("label", "")
            record.gat_probability = gat_misinfo_probability
            record.gat_label = gat_label
            record.graph_score = fusion_result["graph_score"]
            record.hybrid_score = fusion_result["hybrid_score"]
            record.final_label = fusion_result["final_label"]
            record.save(
                update_fields=[
                    "claim_evidence",
                    "claim_evidence_score",
                    "claim_evidence_label",
                    "gat_probability",
                    "gat_label",
                    "graph_score",
                    "hybrid_score",
                    "final_label",
                ]
            )
            updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Updated GAT scores for {updated_count} prediction records."
            )
        )

    def load_graph_data(self, graph_data_dir):
        with open(os.path.join(graph_data_dir, "features.json"), encoding="utf-8") as file:
            features = json.load(file)

        with open(os.path.join(graph_data_dir, "edge_index.json"), encoding="utf-8") as file:
            edge_index = json.load(file)

        with open(os.path.join(graph_data_dir, "labels.json"), encoding="utf-8") as file:
            labels = json.load(file)

        features = torch.tensor(features, dtype=torch.float32)

        if edge_index:
            edge_index = torch.tensor(edge_index, dtype=torch.long).t().contiguous()
            reverse_edges = torch.stack([edge_index[1], edge_index[0]], dim=0)
            self_edges = torch.arange(features.size(0), dtype=torch.long)
            self_edges = torch.stack([self_edges, self_edges], dim=0)
            edge_index = torch.cat([edge_index, reverse_edges, self_edges], dim=1)
        else:
            self_edges = torch.arange(features.size(0), dtype=torch.long)
            edge_index = torch.stack([self_edges, self_edges], dim=0)

        return features, edge_index, labels
