import json
import os
import random

import torch
from django.conf import settings
from django.core.management.base import BaseCommand
from torch.nn import functional as F

from mlmodel.gat import FactifyGAT


class Command(BaseCommand):
    help = "Train a pure-PyTorch GAT model from exported Factify KG JSON files"

    def add_arguments(self, parser):
        parser.add_argument("--epochs", type=int, default=100)
        parser.add_argument("--hidden-dim", type=int, default=16)
        parser.add_argument("--learning-rate", type=float, default=0.01)
        parser.add_argument("--graph-data-dir", type=str, default=None)
        parser.add_argument(
            "--device",
            type=str,
            default="auto",
            choices=["auto", "cuda", "cpu"],
            help="Training device. Use cpu if the full graph does not fit in GPU memory.",
        )

    def handle(self, *args, **options):
        graph_data_dir = options["graph_data_dir"] or os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "graph_data",
        )

        features, edge_index, labels = self.load_graph_data(graph_data_dir)

        if len(labels) < 2:
            self.stderr.write(
                "Not enough labeled SocialMediaPost nodes for GAT training. "
                "Create/export more PredictionRecord examples first."
            )
            return

        if options["device"] == "auto":
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            device = torch.device(options["device"])

        if device.type == "cuda":
            torch.cuda.empty_cache()

        features = features.to(device)
        edge_index = edge_index.to(device)

        labeled_indices = torch.tensor(
            [item["node_index"] for item in labels],
            dtype=torch.long,
            device=device,
        )
        label_values = torch.tensor(
            [item["label_id"] for item in labels],
            dtype=torch.long,
            device=device,
        )

        train_mask, test_mask = self.build_train_test_masks(
            len(labels),
            device,
        )

        model = FactifyGAT(
            input_dim=features.size(1),
            hidden_dim=options["hidden_dim"],
            output_dim=2,
        ).to(device)

        optimizer = torch.optim.Adam(
            model.parameters(),
            lr=options["learning_rate"],
            weight_decay=5e-4,
        )

        self.stdout.write(
            f"Training GAT on {features.size(0)} nodes, "
            f"{edge_index.size(1)} edges, {len(labels)} labeled posts."
        )
        self.stdout.write(f"Using device: {device}")

        for epoch in range(1, options["epochs"] + 1):
            model.train()
            optimizer.zero_grad()

            logits = model(features, edge_index)
            labeled_logits = logits[labeled_indices]
            loss = F.cross_entropy(
                labeled_logits[train_mask],
                label_values[train_mask],
            )

            loss.backward()
            optimizer.step()

            if epoch == 1 or epoch % 10 == 0 or epoch == options["epochs"]:
                train_accuracy = self.calculate_accuracy(
                    labeled_logits[train_mask],
                    label_values[train_mask],
                )
                test_accuracy = self.calculate_accuracy(
                    labeled_logits[test_mask],
                    label_values[test_mask],
                )
                self.stdout.write(
                    f"Epoch {epoch:03d} | "
                    f"loss={loss.item():.4f} | "
                    f"train_acc={train_accuracy:.4f} | "
                    f"test_acc={test_accuracy:.4f}"
                )

        save_dir = os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "saved_models",
            "gat_factify",
        )
        os.makedirs(save_dir, exist_ok=True)

        model_path = os.path.join(save_dir, "gat_model.pt")
        torch.save(
            {
                "model_state_dict": model.state_dict(),
                "input_dim": features.size(1),
                "hidden_dim": options["hidden_dim"],
                "output_dim": 2,
            },
            model_path,
        )

        self.stdout.write(
            self.style.SUCCESS(f"GAT model saved to: {model_path}")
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

        labels = [
            item
            for item in labels
            if item.get("label_id") in [0, 1]
        ]

        return features, edge_index, labels

    def build_train_test_masks(self, label_count, device):
        indices = list(range(label_count))
        random.seed(42)
        random.shuffle(indices)

        train_size = max(1, int(label_count * 0.8))
        if train_size == label_count and label_count > 1:
            train_size = label_count - 1

        train_indices = set(indices[:train_size])
        train_mask = torch.tensor(
            [index in train_indices for index in range(label_count)],
            dtype=torch.bool,
            device=device,
        )
        test_mask = ~train_mask

        return train_mask, test_mask

    def calculate_accuracy(self, logits, labels):
        if labels.numel() == 0:
            return 0.0

        predictions = torch.argmax(logits, dim=1)
        return (predictions == labels).float().mean().item()
