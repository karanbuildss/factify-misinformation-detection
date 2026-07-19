import json
import os

import torch
from django.conf import settings
from torch import nn


FEATURE_NAMES = [
    "bert_misinformation_probability",
    "graph_score",
    "claim_evidence_probability",
    "external_evidence_probability",
    "gat_probability",
]


class AttentionFusionModel(nn.Module):
    def __init__(self, num_features=None, hidden_dim=16):
        super().__init__()
        self.num_features = num_features or len(FEATURE_NAMES)
        self.feature_projection = nn.Linear(1, hidden_dim)
        self.feature_type_embedding = nn.Embedding(self.num_features, hidden_dim)
        self.attention = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, 1),
        )
        self.classifier = nn.Linear(hidden_dim, 2)

    def forward(self, features, mask):
        feature_values = features.unsqueeze(-1)
        projected = self.feature_projection(feature_values)

        feature_ids = torch.arange(
            self.num_features,
            device=features.device,
        )
        projected = projected + self.feature_type_embedding(feature_ids)

        attention_logits = self.attention(projected).squeeze(-1)
        attention_logits = attention_logits.masked_fill(mask <= 0, -1e9)
        attention_weights = torch.softmax(attention_logits, dim=1)

        context = torch.sum(projected * attention_weights.unsqueeze(-1), dim=1)
        logits = self.classifier(context)

        return logits, attention_weights


def get_attention_fusion_dir():
    return os.path.join(
        settings.BASE_DIR,
        "mlmodel",
        "saved_models",
        "attention_fusion",
    )


def get_attention_fusion_model_path():
    return os.path.join(get_attention_fusion_dir(), "attention_fusion.pt")


def get_attention_fusion_metadata_path():
    return os.path.join(get_attention_fusion_dir(), "metadata.json")


def build_fusion_feature_vector(
    bert_misinformation_probability,
    graph_score,
    claim_evidence=None,
    external_evidence=None,
    gat_probability=None,
):
    claim_probability = 0.5
    claim_mask = 0.0
    if claim_evidence and claim_evidence.get("matched"):
        claim_mask = 1.0
        if claim_evidence.get("label") == "misinformation":
            claim_probability = float(claim_evidence.get("score", 0.5))
        elif claim_evidence.get("label") == "accurate":
            claim_probability = 1.0 - float(claim_evidence.get("score", 0.5))

    external_probability = 0.5
    external_mask = 0.0
    if external_evidence and external_evidence.get("available"):
        external_mask = 1.0
        external_probability = float(external_evidence.get("score", 0.5))

    gat_value = 0.5
    gat_mask = 0.0
    if gat_probability is not None:
        gat_mask = 1.0
        gat_value = float(gat_probability)

    features = [
        float(bert_misinformation_probability),
        float(graph_score or 0.0),
        claim_probability,
        external_probability,
        gat_value,
    ]
    mask = [
        1.0,
        1.0,
        claim_mask,
        external_mask,
        gat_mask,
    ]

    return features, mask


def load_attention_fusion_model(device=None):
    model_path = get_attention_fusion_model_path()
    metadata_path = get_attention_fusion_metadata_path()

    if not os.path.exists(model_path):
        return None, {}

    device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")

    metadata = {}
    if os.path.exists(metadata_path):
        with open(metadata_path, "r", encoding="utf-8") as metadata_file:
            metadata = json.load(metadata_file)

    model = AttentionFusionModel(
        num_features=len(FEATURE_NAMES),
        hidden_dim=metadata.get("hidden_dim", 16),
    )
    model.load_state_dict(torch.load(model_path, map_location=device))
    model.to(device)
    model.eval()

    return model, metadata


def predict_attention_fusion(
    bert_misinformation_probability,
    graph_score,
    claim_evidence=None,
    external_evidence=None,
    gat_probability=None,
):
    model, metadata = load_attention_fusion_model()

    if model is None:
        return {
            "available": False,
            "reason": "Attention fusion model is not trained yet.",
        }

    device = next(model.parameters()).device
    features, mask = build_fusion_feature_vector(
        bert_misinformation_probability=bert_misinformation_probability,
        graph_score=graph_score,
        claim_evidence=claim_evidence,
        external_evidence=external_evidence,
        gat_probability=gat_probability,
    )
    trained_feature_names = metadata.get("trained_feature_names")
    if trained_feature_names:
        mask = [
            feature_mask if feature_name in trained_feature_names else 0.0
            for feature_name, feature_mask in zip(FEATURE_NAMES, mask)
        ]

    feature_tensor = torch.tensor([features], dtype=torch.float32, device=device)
    mask_tensor = torch.tensor([mask], dtype=torch.float32, device=device)

    with torch.no_grad():
        logits, attention_weights = model(feature_tensor, mask_tensor)
        probabilities = torch.softmax(logits, dim=1).squeeze(0)

    misinformation_probability = float(probabilities[1].item())
    final_label = "misinformation" if misinformation_probability >= 0.5 else "accurate"
    weights = attention_weights.squeeze(0).detach().cpu().tolist()

    return {
        "available": True,
        "method": "attention_fusion",
        "hybrid_score": misinformation_probability,
        "final_label": final_label,
        "attention_weights": [
            {
                "feature": feature_name,
                "value": feature_value,
                "available": bool(feature_mask),
                "weight": float(weight),
            }
            for feature_name, feature_value, feature_mask, weight in zip(
                FEATURE_NAMES,
                features,
                mask,
                weights,
            )
        ],
        "metadata": metadata,
    }
