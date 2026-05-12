import os
import re
from functools import lru_cache

import torch
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import PredictionRecord
from .fusion import run_hybrid_fusion
from .claim_evidence import detect_claim_evidence


from transformers import BertForSequenceClassification, BertTokenizerFast
from lime.lime_text import LimeTextExplainer


@lru_cache(maxsize=1)
def load_bert_model():
    model_dir = os.path.join(
        settings.BASE_DIR,
        "mlmodel",
        "saved_models",
        "bert_factify",
    )

    tokenizer = BertTokenizerFast.from_pretrained(model_dir)
    model = BertForSequenceClassification.from_pretrained(model_dir)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    model.eval()

    return tokenizer, model, device

def bert_predict_proba(texts):
    tokenizer, model, device = load_bert_model()

    encoded = tokenizer(
        list(texts),
        truncation=True,
        padding=True,
        max_length=128,
        return_tensors="pt",
    )

    input_ids = encoded["input_ids"].to(device)
    attention_mask = encoded["attention_mask"].to(device)

    with torch.no_grad():
        outputs = model(
            input_ids=input_ids,
            attention_mask=attention_mask,
        )

        probabilities = torch.softmax(outputs.logits, dim=1)

    return probabilities.cpu().numpy()

def get_lime_explanation(text, predicted_label):
    class_names = ["accurate", "misinformation"]

    explainer = LimeTextExplainer(
        class_names=class_names,
    )

    label_id = class_names.index(predicted_label)

    explanation = explainer.explain_instance(
        text,
        bert_predict_proba,
        labels=[label_id],
        num_features=8,
        num_samples=100,
    )

    word_weights = explanation.as_list(label=label_id)

    return [
        {
            "word": word,
            "weight": weight,
            "direction": "supports" if weight > 0 else "opposes",
        }
        for word, weight in word_weights
    ]


def explain_prediction(text, result):
    lower_text = text.lower()

    domain_keywords = {
        "Healthcare": [
            "covid", "vaccine", "vaccination", "virus", "disease", "doctor",
            "clinical", "trial", "mask", "who", "fda", "medicine", "health",
        ],
        "Political": [
            "election", "government", "president", "minister", "policy",
            "party", "vote", "parliament", "senator", "congress",
        ],
        "Education": [
            "school", "university", "student", "teacher", "exam", "college",
            "curriculum", "education",
        ],
    }

    misinformation_cues = [
        "microchip", "tracking", "track people", "changes your dna",
        "change your dna", "5g", "bleach", "guaranteed cure", "hoax",
        "fake pandemic", "population control", "infertility in everyone",
        "government tracking",
    ]
    accurate_cues = [
        "world health organization", "who recommends", "clinical trials",
        "fda reviews", "reduce severe disease", "public health agencies",
        "vaccine safety", "medical advice", "immune system",
    ]

    matched_domain = "General"
    for domain, keywords in domain_keywords.items():
        if any(keyword in lower_text for keyword in keywords):
            matched_domain = domain
            break

    highlighted_cues = []
    cue_source = misinformation_cues if result["label"] == "misinformation" else accurate_cues
    for cue in cue_source:
        if cue in lower_text:
            highlighted_cues.append(cue)

    if not highlighted_cues:
        words = re.findall(r"[A-Za-z][A-Za-z-]{3,}", text)
        highlighted_cues = words[:5]

    confidence = result["confidence"]
    if confidence >= 0.85:
        review_status = "High confidence"
    elif confidence >= 0.65:
        review_status = "Moderate confidence; human review recommended"
    else:
        review_status = "Low confidence; human review required"

    if result["label"] == "misinformation":
        claim_hint = "The post contains language patterns associated with disputed or misleading claims."
    else:
        claim_hint = "The post contains language patterns associated with factual or institutionally supported claims."

    return {
        "review_status": review_status,
        "domain": matched_domain,
        "claim_hint": claim_hint,
        "highlighted_cues": highlighted_cues,
        "ontology_mapping": [],
        "limitations": (
            "The BERT label is a text-model prediction. The final label is produced "
            "by hybrid fusion using BERT probability, claim evidence, and graph score."
        ),
    }


def build_ontology_mapping(result):
    domain = result["explanation"]["domain"]
    bert_label = result["label"]
    final_label = result["fusion"]["final_label"]
    claim_evidence = result.get("claim_evidence", {})

    bert_label_node = (
        "BERTMisinformationLabel"
        if bert_label == "misinformation"
        else "BERTAccurateLabel"
    )
    final_label_node = (
        "FinalMisinformationLabel"
        if final_label == "misinformation"
        else "FinalAccurateLabel"
    )

    mapping = [
        "SocialMediaPost -> hasClaim -> ExtractedClaim",
        "SocialMediaPost -> belongsToDomain -> " + domain + "Domain",
        "InformationLabel -> generatedBy -> BERTModel",
        "BERTModel -> predictsInitialLabel -> " + bert_label_node,
        "BERTModel -> hasConfidenceScore -> " + f"{result['confidence']:.4f}",
    ]

    if claim_evidence.get("matched"):
        mapping.extend(
            [
                "ExtractedClaim -> hasClaimEvidence -> " + claim_evidence["theme"],
                claim_evidence["theme"] + " -> evidenceLabel -> " + claim_evidence["label"],
                claim_evidence["theme"] + " -> evidenceScore -> " + f"{claim_evidence['score']:.4f}",
            ]
        )
    else:
        mapping.append("ExtractedClaim -> hasClaimEvidence -> NoMatchedClaimEvidence")

    mapping.extend(
        [
            "InformationLabel -> hasFusionDecision -> HybridFusion",
            "HybridFusion -> usesTextModel -> BERTModel",
            "HybridFusion -> usesClaimEvidence -> ClaimEvidence",
            "HybridFusion -> usesGraphScore -> " + f"{result['fusion']['graph_score']:.4f}",
            "HybridFusion -> hasHybridScore -> " + f"{result['fusion']['hybrid_score']:.4f}",
            "HybridFusion -> hasFinalLabel -> " + final_label_node,
        ]
    )

    return mapping

def build_kg_preview(text, result):
    domain = result["explanation"]["domain"]
    bert_label = result["label"]
    final_label = result["fusion"]["final_label"] if "fusion" in result else result["label"]
    confidence = result["confidence"]
    claim_evidence = result.get("claim_evidence", {})

    bert_label_node = (
        "BERTMisinformationLabel"
        if bert_label == "misinformation"
        else "BERTAccurateLabel"
    )
    final_label_node = (
        "FinalMisinformationLabel"
        if final_label == "misinformation"
        else "FinalAccurateLabel"
    )

    domain_node = f"{domain}Domain"

    nodes = [
        {
            "type": "SocialMediaPost",
            "name": "UserInputPost",
            "description": text,
        },
        {
            "type": "Claim",
            "name": "ExtractedClaim",
            "description": text,
        },
        {
            "type": "Domain",
            "name": domain_node,
            "description": f"{domain} domain classification",
        },
        {
            "type": "InformationLabel",
            "name": "BERTInformationLabel",
            "description": f"BERT initial label: {bert_label} with confidence {confidence:.4f}",
        },
        {
            "type": "InformationLabel",
            "name": bert_label_node,
            "description": f"Initial BERT label: {bert_label}",
        },
        {
            "type": "HybridFusion",
            "name": "HybridFusionDecision",
            "description": (
                "Combines BERT probability, claim evidence, graph score, "
                f"and optional GAT score. Final label: {final_label}"
            ),
        },
        {
            "type": "InformationLabel",
            "name": final_label_node,
            "description": f"Final hybrid label: {final_label}",
        },
        {
            "type": "MLModel",
            "name": "BERTModel",
            "description": "Fine-tuned BERT classifier",
        },
        {
            "type": "XAIExplanation",
            "name": "LIMEExplanation",
            "description": "Local word-importance explanation",
        },
    ]

    if claim_evidence.get("matched"):
        nodes.append(
            {
                "type": "ClaimEvidence",
                "name": claim_evidence["theme"],
                "description": claim_evidence["explanation"],
            }
        )

    relationships = [
        {
            "source": "UserInputPost",
            "relation": "HAS_CLAIM",
            "target": "ExtractedClaim",
        },
        {
            "source": "UserInputPost",
            "relation": "BELONGS_TO_DOMAIN",
            "target": domain_node,
        },
        {
            "source": "UserInputPost",
            "relation": "HAS_INFORMATION_LABEL",
            "target": "BERTInformationLabel",
        },
        {
            "source": "BERTInformationLabel",
            "relation": "GENERATED_BY",
            "target": "BERTModel",
        },
        {
            "source": "BERTModel",
            "relation": "PREDICTS_INITIAL_LABEL",
            "target": bert_label_node,
        },
        {
            "source": "BERTInformationLabel",
            "relation": "HAS_FUSION_DECISION",
            "target": "HybridFusionDecision",
        },
        {
            "source": "HybridFusionDecision",
            "relation": "USES_TEXT_MODEL",
            "target": "BERTModel",
        },
        {
            "source": "HybridFusionDecision",
            "relation": "HAS_FINAL_LABEL",
            "target": final_label_node,
        },
        {
            "source": "BERTModel",
            "relation": "EXPLAINED_BY",
            "target": "LIMEExplanation",
        },
    ]

    if claim_evidence.get("matched"):
        relationships.append(
            {
                "source": "ExtractedClaim",
                "relation": "HAS_CLAIM_EVIDENCE",
                "target": claim_evidence["theme"],
            }
        )
        relationships.append(
            {
                "source": "HybridFusionDecision",
                "relation": "USES_CLAIM_EVIDENCE",
                "target": claim_evidence["theme"],
            }
        )

    return {
        "nodes": nodes,
        "relationships": relationships,
    }

def extract_claim_text(text):
    cleaned_text = " ".join(text.split())
    return cleaned_text


def extract_entities(text):
    entity_keywords = {
        "COVID-19": ["covid", "covid-19", "coronavirus"],
        "Vaccine": ["vaccine", "vaccines", "vaccination", "booster"],
        "World Health Organization": ["world health organization", "who"],
        "FDA": ["fda", "food and drug administration"],
        "Government": ["government", "state", "federal"],
        "5G": ["5g"],
        "DNA": ["dna"],
        "Microchip": ["microchip", "microchips", "tracking chip"],
        "Clinical Trial": ["clinical trial", "clinical trials"],
    }

    lower_text = text.lower()
    entities = []

    for entity_name, keywords in entity_keywords.items():
        if any(keyword in lower_text for keyword in keywords):
            entities.append(
                {
                    "name": entity_name,
                    "type": "Entity",
                }
            )

    return entities


def get_bert_embedding(text):
    tokenizer, model, device = load_bert_model()

    encoding = tokenizer(
        text,
        truncation=True,
        padding="max_length",
        max_length=128,
        return_tensors="pt",
    )

    input_ids = encoding["input_ids"].to(device)
    attention_mask = encoding["attention_mask"].to(device)

    with torch.no_grad():
        outputs = model.bert(
            input_ids=input_ids,
            attention_mask=attention_mask,
        )

        cls_embedding = outputs.last_hidden_state[:, 0, :]

    return cls_embedding.squeeze(0).cpu().tolist()



def predict_with_bert(text):
    tokenizer, model, device = load_bert_model()

    encoding = tokenizer(
        text,
        truncation=True,
        padding="max_length",
        max_length=128,
        return_tensors="pt",
    )

    input_ids = encoding["input_ids"].to(device)
    attention_mask = encoding["attention_mask"].to(device)

    with torch.no_grad():
        outputs = model(
            input_ids=input_ids,
            attention_mask=attention_mask,
        )

        probabilities = torch.softmax(outputs.logits, dim=1)
        predicted_id = torch.argmax(probabilities, dim=1).item()
        confidence = probabilities[0][predicted_id].item()

    id_to_label = {
        0: "accurate",
        1: "misinformation",
    }

    result = {
        "label": id_to_label[predicted_id],
        "confidence": confidence,
        "accurate_probability": probabilities[0][0].item(),
        "misinformation_probability": probabilities[0][1].item(),
    }

    result["lime_explanation"] = get_lime_explanation(
        text,
        result["label"],
    )

    result["explanation"] = explain_prediction(text, result)

    claim_text = extract_claim_text(text)
    entities = extract_entities(text)
    claim_evidence = detect_claim_evidence(text)

    result["claim_text"] = claim_text
    result["extracted_entities"] = entities
    result["claim_evidence"] = claim_evidence

    fusion_result = run_hybrid_fusion(
        text=text,
        bert_misinformation_probability=result["misinformation_probability"],
        domain=result["explanation"]["domain"],
        entities=entities,
        lime_explanation=result["lime_explanation"],
        claim_evidence=claim_evidence,
    )

    result["fusion"] = fusion_result
    result["explanation"]["ontology_mapping"] = build_ontology_mapping(result)
    result["kg_preview"] = build_kg_preview(text, result)


    bert_embedding = get_bert_embedding(text)

    prediction_record = PredictionRecord.objects.create(
        input_text=text,
        predicted_label=result["label"],
        confidence=result["confidence"],
        accurate_probability=result["accurate_probability"],
        misinformation_probability=result["misinformation_probability"],
        detected_domain=result["explanation"]["domain"],
        claim_text=claim_text,
        extracted_entities=entities,
        lime_explanation=result["lime_explanation"],
        bert_embedding=bert_embedding,
        kg_nodes=result["kg_preview"]["nodes"],
        kg_relationships=result["kg_preview"]["relationships"],
        claim_evidence=claim_evidence,
        claim_evidence_score=claim_evidence.get("score", 0.0),
        claim_evidence_label=claim_evidence.get("label", ""),
        graph_score=fusion_result["graph_score"],
        hybrid_score=fusion_result["hybrid_score"],
        final_label=fusion_result["final_label"],
        model_name="bert-base-uncased",
        xai_method="LIME",
    )

    result["prediction_record_id"] = prediction_record.id

    return result





@login_required(login_url="/admin/login/")
def predict_view(request):
    result = None
    input_text = ""

    if request.method == "POST":
        input_text = request.POST.get("text", "").strip()

        if input_text:
            result = predict_with_bert(input_text)

    context = {
        "input_text": input_text,
        "result": result,
    }

    return render(request, "mlmodel/predict.html", context)
