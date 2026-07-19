import json
import os
import random

import torch
from django.core.management.base import BaseCommand
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from tqdm import tqdm

from annotation.models import InformationLabel
from mlmodel.attention_fusion import (
    AttentionFusionModel,
    FEATURE_NAMES,
    build_fusion_feature_vector,
    get_attention_fusion_dir,
    get_attention_fusion_metadata_path,
    get_attention_fusion_model_path,
)
from mlmodel.claim_evidence import detect_claim_evidence
from mlmodel.domain_classifier import classify_domain
from mlmodel.fusion import calculate_graph_score
from mlmodel.views import bert_predict_proba, extract_entities


class Command(BaseCommand):
    help = "Train an attention-based fusion layer using annotated posts"

    def add_arguments(self, parser):
        parser.add_argument("--epochs", type=int, default=50)
        parser.add_argument("--batch-size", type=int, default=64)
        parser.add_argument("--hidden-dim", type=int, default=16)
        parser.add_argument("--learning-rate", type=float, default=0.001)
        parser.add_argument("--max-samples-per-class", type=int, default=1000)
        parser.add_argument(
            "--bert-batch-size",
            type=int,
            default=16,
            help="Mini-batch size used when extracting BERT probabilities.",
        )
        parser.add_argument(
            "--device",
            choices=["auto", "cpu", "cuda"],
            default="auto",
        )

    def handle(self, *args, **options):
        device = self.get_device(options["device"])
        self.stdout.write(f"Using device: {device}")

        examples = self.load_examples(options["max_samples_per_class"])
        if len(examples) < 20:
            self.stderr.write("Not enough annotated examples to train attention fusion.")
            return

        self.stdout.write(f"Building fusion features for {len(examples)} annotated posts...")
        features, masks, labels = self.build_dataset(
            examples,
            options["bert_batch_size"],
        )

        train_data, test_data = self.split_dataset(features, masks, labels)

        model = AttentionFusionModel(
            num_features=len(FEATURE_NAMES),
            hidden_dim=options["hidden_dim"],
        ).to(device)

        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=options["learning_rate"],
            weight_decay=0.01,
        )
        loss_fn = nn.CrossEntropyLoss()

        train_loader = DataLoader(
            TensorDataset(*train_data),
            batch_size=options["batch_size"],
            shuffle=True,
        )

        for epoch in range(1, options["epochs"] + 1):
            model.train()
            total_loss = 0.0

            for batch_features, batch_masks, batch_labels in train_loader:
                batch_features = batch_features.to(device)
                batch_masks = batch_masks.to(device)
                batch_labels = batch_labels.to(device)

                optimizer.zero_grad()
                logits, _attention_weights = model(batch_features, batch_masks)
                loss = loss_fn(logits, batch_labels)
                loss.backward()
                optimizer.step()

                total_loss += loss.item()

            if epoch == 1 or epoch % 10 == 0 or epoch == options["epochs"]:
                train_acc = self.evaluate(model, train_data, device)
                test_acc = self.evaluate(model, test_data, device)
                avg_loss = total_loss / max(len(train_loader), 1)
                self.stdout.write(
                    f"Epoch {epoch:03d} | loss={avg_loss:.4f} "
                    f"| train_acc={train_acc:.4f} | test_acc={test_acc:.4f}"
                )

        os.makedirs(get_attention_fusion_dir(), exist_ok=True)
        torch.save(model.state_dict(), get_attention_fusion_model_path())

        metadata = {
            "model_type": "feature_attention_fusion",
            "hidden_dim": options["hidden_dim"],
            "feature_names": FEATURE_NAMES,
            "trained_feature_names": [
                "bert_misinformation_probability",
                "graph_score",
                "claim_evidence_probability",
            ],
            "train_examples": int(train_data[0].shape[0]),
            "test_examples": int(test_data[0].shape[0]),
            "description": (
                "Trainable attention fusion layer over BERT, graph, claim "
                "evidence, external evidence, and GAT probability signals."
            ),
        }
        with open(get_attention_fusion_metadata_path(), "w", encoding="utf-8") as file:
            json.dump(metadata, file, indent=2)

        self.stdout.write(
            self.style.SUCCESS(
                f"Attention fusion model saved to: {get_attention_fusion_model_path()}"
            )
        )

    def get_device(self, requested_device):
        if requested_device == "cuda":
            return torch.device("cuda")
        if requested_device == "cpu":
            return torch.device("cpu")
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def load_examples(self, max_samples_per_class):
        labels = ["accurate", "misinformation"]
        examples = []

        for label in labels:
            label_examples = list(
                InformationLabel.objects
                .select_related("post")
                .filter(label=label)
                .order_by("?")[:max_samples_per_class]
            )
            examples.extend(label_examples)

        random.shuffle(examples)
        return examples

    def build_dataset(self, examples, bert_batch_size):
        texts = [example.post.post_text for example in examples]
        probability_batches = []

        for start in tqdm(
            range(0, len(texts), bert_batch_size),
            desc="Extracting BERT probabilities",
        ):
            batch_texts = texts[start:start + bert_batch_size]
            probabilities = bert_predict_proba(batch_texts)
            probability_batches.extend(probabilities)

        feature_rows = []
        mask_rows = []
        label_rows = []

        for example, probability in tqdm(
            zip(examples, probability_batches),
            total=len(examples),
            desc="Building fusion feature rows",
        ):
            text = example.post.post_text
            domain_result = classify_domain(text)
            entities = extract_entities(text)
            claim_evidence = detect_claim_evidence(text)

            graph_score = calculate_graph_score(
                text=text,
                domain=domain_result["domain"],
                entities=entities,
                lime_explanation=[],
            )

            features, mask = build_fusion_feature_vector(
                bert_misinformation_probability=float(probability[1]),
                graph_score=graph_score,
                claim_evidence=claim_evidence,
                external_evidence=None,
                gat_probability=None,
            )

            feature_rows.append(features)
            mask_rows.append(mask)
            label_rows.append(1 if example.label == "misinformation" else 0)

        return (
            torch.tensor(feature_rows, dtype=torch.float32),
            torch.tensor(mask_rows, dtype=torch.float32),
            torch.tensor(label_rows, dtype=torch.long),
        )

    def split_dataset(self, features, masks, labels):
        total = labels.shape[0]
        indices = list(range(total))
        random.shuffle(indices)

        split_index = max(1, int(total * 0.8))
        train_indices = indices[:split_index]
        test_indices = indices[split_index:] or indices[:1]

        return (
            (
                features[train_indices],
                masks[train_indices],
                labels[train_indices],
            ),
            (
                features[test_indices],
                masks[test_indices],
                labels[test_indices],
            ),
        )

    def evaluate(self, model, data, device):
        model.eval()
        features, masks, labels = data
        features = features.to(device)
        masks = masks.to(device)
        labels = labels.to(device)

        with torch.no_grad():
            logits, _attention_weights = model(features, masks)
            predictions = torch.argmax(logits, dim=1)

        return float((predictions == labels).float().mean().item())
