import os
import re
from functools import lru_cache

import torch
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

from .models import PredictionRecord
from .fusion import (
    apply_claim_evidence_override,
    apply_external_evidence_override,
    get_final_label,
    run_hybrid_fusion,
)
from .claim_evidence import detect_claim_evidence
from .domain_classifier import classify_domain
from .evidence_retrieval import retrieve_external_evidence
from .graph_features import get_neo4j_driver
from .attention_fusion import predict_attention_fusion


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


def get_shap_explanation(text, predicted_label):
    try:
        import shap
    except ImportError:
        return {
            "available": False,
            "reason": "SHAP is not installed. Install with: pip install shap",
            "items": [],
        }

    class_names = ["accurate", "misinformation"]
    label_id = class_names.index(predicted_label)

    try:
        tokenizer, model, device = load_bert_model()
        masker = shap.maskers.Text(tokenizer)
        explainer = shap.Explainer(
            bert_predict_proba,
            masker,
            output_names=class_names,
            algorithm="partition",
        )
        shap_values = explainer(
            [text],
            max_evals=120,
            batch_size=8,
        )

        token_values = shap_values.values[0]
        tokens = shap_values.data[0]

        if len(token_values.shape) > 1:
            token_values = token_values[:, label_id]

        items = []
        for token, value in zip(tokens, token_values):
            cleaned_token = str(token).strip()
            if not cleaned_token:
                continue

            numeric_value = float(value)
            items.append(
                {
                    "word": cleaned_token,
                    "weight": numeric_value,
                    "direction": "supports" if numeric_value > 0 else "opposes",
                }
            )

        items = sorted(
            items,
            key=lambda item: abs(item["weight"]),
            reverse=True,
        )[:8]

        return {
            "available": True,
            "reason": "",
            "items": items,
        }
    except Exception as error:
        return {
            "available": False,
            "reason": f"SHAP explanation could not be generated: {error}",
            "items": [],
        }


def explain_prediction(text, result):
    domain_result = classify_domain(text)
    lower_text = text.lower()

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
        "domain": domain_result["domain"],
        "domain_confidence": domain_result["confidence"],
        "domain_source": domain_result["source"],
        "domain_probabilities": domain_result.get("probabilities", {}),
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
    external_evidence = result.get("external_evidence", {})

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

    if external_evidence.get("available"):
        mapping.extend(
            [
                "ExtractedClaim -> checkedAgainst -> RealtimeExternalEvidence",
                "RealtimeExternalEvidence -> evidenceStance -> " + external_evidence.get("stance", "unverified"),
                "RealtimeExternalEvidence -> evidenceScore -> " + f"{external_evidence.get('score', 0.5):.4f}",
            ]
        )
    else:
        mapping.append("ExtractedClaim -> checkedAgainst -> NoRealtimeEvidenceMatch")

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


def build_reasoning_summary(result):
    bert_label = result["label"]
    final_label = result["fusion"]["final_label"]
    bert_misinfo = result["misinformation_probability"]
    graph_score = result["fusion"]["graph_score"]
    hybrid_score = result["fusion"]["hybrid_score"]
    domain = result["explanation"]["domain"]
    domain_source = result["explanation"]["domain_source"]
    claim_evidence = result.get("claim_evidence", {})
    external_evidence = result.get("external_evidence", {})

    reasons = [
        (
            f"BERT initially classified this post as {bert_label} with "
            f"{bert_misinfo:.4f} misinformation probability."
        ),
        (
            f"The domain classifier assigned the post to {domain} "
            f"using {domain_source}."
        ),
    ]

    if claim_evidence.get("matched"):
        reasons.append(
            "The claim evidence layer matched the theme "
            f"'{claim_evidence['theme']}' with evidence label "
            f"{claim_evidence['label']} and score {claim_evidence['score']:.4f}."
        )
        reasons.append(claim_evidence["explanation"])
    else:
        reasons.append(
            "No curated claim-evidence theme matched this post, so no extra "
            "claim-evidence boost was added."
        )

    if external_evidence.get("available"):
        reasons.append(
            "Realtime evidence retrieval found "
            f"{len(external_evidence.get('sources', []))} external source(s). "
            f"Evidence stance: {external_evidence.get('stance', 'unverified')}."
        )
        reasons.append(external_evidence.get("summary", "External evidence was retrieved."))
    else:
        reasons.append(
            "Realtime evidence retrieval did not find a directly matching "
            "Google Fact Check or WHO source for this input."
        )

    reasons.append(
        f"The graph-based score is {graph_score:.4f}, and the final hybrid "
        f"score is {hybrid_score:.4f}."
    )

    if bert_label != final_label:
        reasons.append(
            "The final label differs from the BERT-only label because hybrid "
            "fusion combines BERT output with graph and claim-evidence signals."
        )
    else:
        reasons.append(
            "The final label agrees with the BERT-only label after checking "
            "the available graph and evidence signals."
        )

    return {
        "summary": (
            f"Final decision: {final_label}. This decision is based on BERT "
            "text probability, domain context, claim evidence, graph score, "
            "realtime external evidence, and hybrid fusion."
        ),
        "reasons": reasons,
    }


def result_from_prediction_record(record):
    accurate_probability = record.accurate_probability
    misinformation_probability = record.misinformation_probability
    confidence = record.confidence
    label = record.predicted_label

    result = {
        "label": label,
        "confidence": confidence,
        "accurate_probability": accurate_probability,
        "misinformation_probability": misinformation_probability,
        "lime_explanation": record.lime_explanation,
        "shap_explanation": record.shap_explanation,
        "claim_text": record.claim_text,
        "extracted_entities": record.extracted_entities,
        "claim_evidence": record.claim_evidence,
        "external_evidence": record.external_evidence,
        "prediction_record_id": record.id,
        "reused_prediction": True,
        "explanation": {
            "review_status": (
                "High confidence"
                if confidence >= 0.85
                else "Moderate confidence; human review recommended"
                if confidence >= 0.65
                else "Low confidence; human review required"
            ),
            "domain": record.detected_domain,
            "domain_confidence": None,
            "domain_source": "saved_prediction_record",
            "domain_probabilities": {},
            "claim_hint": "",
            "highlighted_cues": [],
            "ontology_mapping": [],
            "limitations": (
                "This result was loaded from a saved prediction record that "
                "already contains GAT scoring."
            ),
        },
        "fusion": {
            "graph_score": record.graph_score,
            "hybrid_score": record.hybrid_score,
            "final_label": record.final_label,
            "gat_probability": record.gat_probability,
            "claim_evidence": record.claim_evidence,
            "external_evidence": record.external_evidence,
            "fusion_method": record.fusion_method,
            "attention_weights": record.attention_weights,
        },
    }

    attach_fusion_display_scores(result)
    result["explanation"]["ontology_mapping"] = build_ontology_mapping(result)
    result["explanation"]["reasoning_summary"] = build_reasoning_summary(result)
    result["kg_preview"] = {
        "nodes": record.kg_nodes,
        "relationships": record.kg_relationships,
    }

    return result


def attach_fusion_display_scores(result):
    fusion = result.get("fusion", {})
    hybrid_score = fusion.get("hybrid_score")

    try:
        misinformation_risk = float(hybrid_score)
    except (TypeError, ValueError):
        misinformation_risk = 0.0

    misinformation_risk = max(0.0, min(1.0, misinformation_risk))
    final_label = fusion.get("final_label")

    if final_label == "misinformation":
        final_confidence = misinformation_risk
    elif final_label == "accurate":
        final_confidence = 1.0 - misinformation_risk
    else:
        final_confidence = max(misinformation_risk, 1.0 - misinformation_risk)

    fusion["misinformation_risk"] = misinformation_risk
    fusion["accurate_side_score"] = 1.0 - misinformation_risk
    fusion["final_confidence"] = final_confidence
    result["fusion"] = fusion

    return result


def apply_evidence_priority_after_fusion(
    fusion_result,
    claim_evidence=None,
    external_evidence=None,
):
    original_score = float(fusion_result.get("hybrid_score", 0.0) or 0.0)
    hybrid_score = apply_claim_evidence_override(
        hybrid_score=original_score,
        claim_evidence=claim_evidence,
    )
    hybrid_score = apply_external_evidence_override(
        hybrid_score=hybrid_score,
        external_evidence=external_evidence,
    )

    if hybrid_score != original_score:
        fusion_result["hybrid_score"] = hybrid_score
        fusion_result["final_label"] = get_final_label(hybrid_score)
        fusion_result["evidence_priority_applied"] = True

        method = fusion_result.get("fusion_method") or "weighted_late_fusion"
        if "evidence_priority" not in method:
            fusion_result["fusion_method"] = f"{method}+evidence_priority"
    else:
        fusion_result["evidence_priority_applied"] = False

    return fusion_result


def refresh_external_evidence_for_record(record):
    if record.external_evidence:
        fusion_result = {
            "hybrid_score": record.hybrid_score,
            "final_label": record.final_label,
            "fusion_method": record.fusion_method,
        }
        fusion_result = apply_evidence_priority_after_fusion(
            fusion_result=fusion_result,
            claim_evidence=record.claim_evidence,
            external_evidence=record.external_evidence,
        )

        if (
            fusion_result["hybrid_score"] != record.hybrid_score
            or fusion_result["final_label"] != record.final_label
            or fusion_result["fusion_method"] != record.fusion_method
        ):
            record.hybrid_score = fusion_result["hybrid_score"]
            record.final_label = fusion_result["final_label"]
            record.fusion_method = fusion_result["fusion_method"]
            record.save(
                update_fields=[
                    "hybrid_score",
                    "final_label",
                    "fusion_method",
                ]
            )

        return record

    external_evidence = retrieve_external_evidence(
        record.claim_text or record.input_text,
        domain=record.detected_domain,
    )

    fusion_result = run_hybrid_fusion(
        text=record.input_text,
        bert_misinformation_probability=record.misinformation_probability,
        domain=record.detected_domain,
        entities=record.extracted_entities,
        lime_explanation=record.lime_explanation,
        gat_probability=record.gat_probability,
        claim_evidence=record.claim_evidence,
        external_evidence=external_evidence,
    )

    attention_result = predict_attention_fusion(
        bert_misinformation_probability=record.misinformation_probability,
        graph_score=fusion_result["graph_score"],
        claim_evidence=record.claim_evidence,
        external_evidence=external_evidence,
        gat_probability=record.gat_probability,
    )
    if attention_result.get("available"):
        fusion_result["hybrid_score"] = attention_result["hybrid_score"]
        fusion_result["final_label"] = attention_result["final_label"]
        fusion_result["fusion_method"] = "attention_fusion"
        fusion_result["attention_weights"] = attention_result["attention_weights"]
    else:
        fusion_result["fusion_method"] = "weighted_late_fusion"
        fusion_result["attention_weights"] = []

    fusion_result = apply_evidence_priority_after_fusion(
        fusion_result=fusion_result,
        claim_evidence=record.claim_evidence,
        external_evidence=external_evidence,
    )

    record.external_evidence = external_evidence
    record.external_evidence_score = external_evidence.get("score", 0.5)
    record.external_evidence_stance = external_evidence.get("stance", "")
    record.graph_score = fusion_result["graph_score"]
    record.hybrid_score = fusion_result["hybrid_score"]
    record.final_label = fusion_result["final_label"]
    record.fusion_method = fusion_result["fusion_method"]
    record.attention_weights = fusion_result["attention_weights"]
    record.save(
        update_fields=[
            "external_evidence",
            "external_evidence_score",
            "external_evidence_stance",
            "graph_score",
            "hybrid_score",
            "final_label",
            "fusion_method",
            "attention_weights",
        ]
    )

    return record


def build_kg_preview(text, result):
    domain = result["explanation"]["domain"]
    bert_label = result["label"]
    final_label = result["fusion"]["final_label"] if "fusion" in result else result["label"]
    confidence = result["confidence"]
    claim_evidence = result.get("claim_evidence", {})
    external_evidence = result.get("external_evidence", {})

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

    if external_evidence.get("available"):
        nodes.append(
            {
                "type": "ExternalEvidence",
                "name": "RealtimeExternalEvidence",
                "description": external_evidence.get("summary", ""),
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

    if external_evidence.get("available"):
        relationships.append(
            {
                "source": "ExtractedClaim",
                "relation": "CHECKED_AGAINST",
                "target": "RealtimeExternalEvidence",
            }
        )
        relationships.append(
            {
                "source": "HybridFusionDecision",
                "relation": "USES_EXTERNAL_EVIDENCE",
                "target": "RealtimeExternalEvidence",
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
    existing_record = (
        PredictionRecord.objects
        .filter(input_text=text, gat_probability__isnull=False)
        .order_by("-created_at")
        .first()
    )

    if existing_record:
        existing_record = refresh_external_evidence_for_record(existing_record)
        return result_from_prediction_record(existing_record)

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
    result["shap_explanation"] = get_shap_explanation(
        text,
        result["label"],
    )

    result["explanation"] = explain_prediction(text, result)

    claim_text = extract_claim_text(text)
    entities = extract_entities(text)
    claim_evidence = detect_claim_evidence(text)
    external_evidence = retrieve_external_evidence(
        claim_text,
        domain=result["explanation"]["domain"],
    )

    result["claim_text"] = claim_text
    result["extracted_entities"] = entities
    result["claim_evidence"] = claim_evidence
    result["external_evidence"] = external_evidence

    fusion_result = run_hybrid_fusion(
        text=text,
        bert_misinformation_probability=result["misinformation_probability"],
        domain=result["explanation"]["domain"],
        entities=entities,
        lime_explanation=result["lime_explanation"],
        claim_evidence=claim_evidence,
        external_evidence=external_evidence,
    )

    attention_result = predict_attention_fusion(
        bert_misinformation_probability=result["misinformation_probability"],
        graph_score=fusion_result["graph_score"],
        claim_evidence=claim_evidence,
        external_evidence=external_evidence,
    )
    if attention_result.get("available"):
        fusion_result["hybrid_score"] = attention_result["hybrid_score"]
        fusion_result["final_label"] = attention_result["final_label"]
        fusion_result["fusion_method"] = "attention_fusion"
        fusion_result["attention_weights"] = attention_result["attention_weights"]
    else:
        fusion_result["fusion_method"] = "weighted_late_fusion"
        fusion_result["attention_weights"] = []

    fusion_result = apply_evidence_priority_after_fusion(
        fusion_result=fusion_result,
        claim_evidence=claim_evidence,
        external_evidence=external_evidence,
    )

    result["fusion"] = fusion_result
    attach_fusion_display_scores(result)
    result["explanation"]["ontology_mapping"] = build_ontology_mapping(result)
    result["explanation"]["reasoning_summary"] = build_reasoning_summary(result)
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
        shap_explanation=result["shap_explanation"],
        bert_embedding=bert_embedding,
        kg_nodes=result["kg_preview"]["nodes"],
        kg_relationships=result["kg_preview"]["relationships"],
        claim_evidence=claim_evidence,
        claim_evidence_score=claim_evidence.get("score", 0.0),
        claim_evidence_label=claim_evidence.get("label", ""),
        external_evidence=external_evidence,
        external_evidence_score=external_evidence.get("score", 0.5),
        external_evidence_stance=external_evidence.get("stance", ""),
        graph_score=fusion_result["graph_score"],
        hybrid_score=fusion_result["hybrid_score"],
        final_label=fusion_result["final_label"],
        fusion_method=fusion_result["fusion_method"],
        attention_weights=fusion_result["attention_weights"],
        model_name="bert-base-uncased",
        xai_method="LIME + SHAP",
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


@login_required(login_url="/admin/login/")
def prediction_graph_api(request, record_id):
    driver = None

    try:
        record = PredictionRecord.objects.get(id=record_id)
    except PredictionRecord.DoesNotExist:
        return JsonResponse(
            {
                "ok": False,
                "source": "none",
                "error": "Prediction record not found.",
                "nodes": [],
                "relationships": [],
            },
            status=404,
        )

    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            graph = fetch_prediction_graph_from_neo4j(session, record_id)
    except Exception as error:
        return JsonResponse(
            {
                "ok": False,
                "source": "preview_fallback",
                "error": str(error),
                "nodes": record.kg_nodes,
                "relationships": record.kg_relationships,
            }
        )
    finally:
        if driver:
            try:
                driver.close()
            except Exception:
                pass

    if not graph["nodes"]:
        return JsonResponse(
            {
                "ok": False,
                "source": "preview_fallback",
                "error": "No Neo4j graph found for this prediction. Export predictions to Neo4j first.",
                "nodes": record.kg_nodes,
                "relationships": record.kg_relationships,
            }
        )

    return JsonResponse(
        {
            "ok": True,
            "source": "neo4j",
            "error": "",
            "nodes": graph["nodes"],
            "relationships": graph["relationships"],
        }
    )


def fetch_prediction_graph_from_neo4j(session, record_id):
    result = session.run(
        """
        MATCH path = (post:SocialMediaPost {record_id: $record_id})-[*1..3]-(connected)
        WITH collect(path) AS paths
        UNWIND paths AS path
        UNWIND nodes(path) AS node
        WITH paths, collect(DISTINCT node) AS graph_nodes
        UNWIND paths AS path
        UNWIND relationships(path) AS relationship
        RETURN graph_nodes, collect(DISTINCT relationship) AS graph_relationships
        """,
        record_id=record_id,
    ).single()

    if not result:
        return {
            "nodes": [],
            "relationships": [],
        }

    nodes = []
    node_ids = set()
    for node in result["graph_nodes"]:
        node_id = node.element_id
        node_ids.add(node_id)
        labels = list(node.labels)
        properties = dict(node)
        node_type = labels[0] if labels else "Node"
        nodes.append(
            {
                "id": node_id,
                "name": get_neo4j_node_name(node_type, properties),
                "type": node_type,
                "description": get_neo4j_node_description(properties),
                "properties": properties,
            }
        )

    relationships = []
    for relationship in result["graph_relationships"]:
        start_id = relationship.start_node.element_id
        end_id = relationship.end_node.element_id

        if start_id not in node_ids or end_id not in node_ids:
            continue

        relationships.append(
            {
                "id": relationship.element_id,
                "source": start_id,
                "target": end_id,
                "relation": relationship.type,
                "properties": dict(relationship),
            }
        )

    return {
        "nodes": nodes,
        "relationships": relationships,
    }


def get_neo4j_node_name(node_type, properties):
    if properties.get("name"):
        return str(properties["name"])
    if properties.get("theme"):
        return str(properties["theme"])
    if properties.get("record_id"):
        return f"{node_type} {properties['record_id']}"
    if properties.get("text"):
        return str(properties["text"])[:40]
    return node_type


def get_neo4j_node_description(properties):
    for key in ["text", "explanation", "final_label", "value", "task"]:
        if properties.get(key):
            return str(properties[key])
    return ""
