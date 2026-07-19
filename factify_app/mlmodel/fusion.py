MISINFORMATION_ENTITY_WEIGHTS = {
    "Microchip": 0.95,
    "5G": 0.9,
    "DNA": 0.85,
    "Government": 0.65,
    "Vaccine": 0.55,
    "COVID-19": 0.5,
}

DOMAIN_RISK_WEIGHTS = {
    "Healthcare": 0.65,
    "Political": 0.6,
    "Education": 0.45,
    "General": 0.4,
}

HIGH_RISK_CUES = [
    "microchip",
    "tracking",
    "track people",
    "changes your dna",
    "change your dna",
    "government tracking",
    "5g",
    "bleach",
    "guaranteed cure",
    "hoax",
    "fake pandemic",
    "population control",
    "infertility",
]


def clamp(value, minimum=0.0, maximum=1.0):
    return max(minimum, min(maximum, value))


def calculate_entity_risk(entities):
    if not entities:
        return 0.0

    scores = []

    for entity in entities:
        entity_name = entity.get("name", "")
        score = MISINFORMATION_ENTITY_WEIGHTS.get(entity_name, 0.35)
        scores.append(score)

    return sum(scores) / len(scores)


def calculate_domain_risk(domain):
    return DOMAIN_RISK_WEIGHTS.get(domain or "General", 0.4)


def calculate_lime_risk(lime_explanation):
    if not lime_explanation:
        return 0.0

    supportive_weights = []

    for item in lime_explanation:
        direction = item.get("direction")
        weight = abs(float(item.get("weight", 0.0)))

        if direction == "supports":
            supportive_weights.append(weight)

    if not supportive_weights:
        return 0.0

    return clamp(sum(supportive_weights))


def calculate_cue_risk(text):
    lower_text = text.lower()

    matches = [
        cue
        for cue in HIGH_RISK_CUES
        if cue in lower_text
    ]

    if not matches:
        return 0.0

    return clamp(len(matches) / 4)


def calculate_graph_score(text, domain, entities, lime_explanation):
    domain_risk = calculate_domain_risk(domain)
    entity_risk = calculate_entity_risk(entities)
    lime_risk = calculate_lime_risk(lime_explanation)
    cue_risk = calculate_cue_risk(text)

    graph_score = (
        0.25 * domain_risk
        + 0.30 * entity_risk
        + 0.25 * lime_risk
        + 0.20 * cue_risk
    )

    return clamp(graph_score)


def calculate_hybrid_score(
    bert_misinformation_probability,
    graph_score,
    gat_probability=None,
    claim_evidence=None,
    external_evidence=None,
):
    claim_probability = None
    if claim_evidence and claim_evidence.get("matched"):
        if claim_evidence.get("label") == "misinformation":
            claim_probability = float(claim_evidence.get("score", 0.0))
        elif claim_evidence.get("label") == "accurate":
            claim_probability = 1.0 - float(claim_evidence.get("score", 0.0))

    external_probability = None
    if external_evidence and external_evidence.get("available"):
        external_probability = float(external_evidence.get("score", 0.5))

    if claim_probability is not None and gat_probability is not None and external_probability is not None:
        hybrid_score = (
            0.35 * bert_misinformation_probability
            + 0.15 * graph_score
            + 0.20 * gat_probability
            + 0.15 * claim_probability
            + 0.15 * external_probability
        )
    elif claim_probability is not None and external_probability is not None:
        hybrid_score = (
            0.45 * bert_misinformation_probability
            + 0.20 * graph_score
            + 0.20 * claim_probability
            + 0.15 * external_probability
        )
    elif gat_probability is not None and external_probability is not None:
        hybrid_score = (
            0.45 * bert_misinformation_probability
            + 0.15 * graph_score
            + 0.25 * gat_probability
            + 0.15 * external_probability
        )
    elif external_probability is not None:
        hybrid_score = (
            0.55 * bert_misinformation_probability
            + 0.20 * graph_score
            + 0.25 * external_probability
        )
    elif claim_probability is not None and gat_probability is not None:
        hybrid_score = (
            0.45 * bert_misinformation_probability
            + 0.20 * graph_score
            + 0.20 * gat_probability
            + 0.15 * claim_probability
        )
    elif claim_probability is not None:
        hybrid_score = (
            0.55 * bert_misinformation_probability
            + 0.25 * graph_score
            + 0.20 * claim_probability
        )
    elif gat_probability is not None:
        hybrid_score = (
            0.55 * bert_misinformation_probability
            + 0.20 * graph_score
            + 0.25 * gat_probability
        )
    else:
        hybrid_score = (
            0.70 * bert_misinformation_probability
            + 0.30 * graph_score
        )

    return clamp(hybrid_score)


def apply_claim_evidence_override(hybrid_score, claim_evidence):
    if not claim_evidence or not claim_evidence.get("matched"):
        return hybrid_score

    evidence_score = float(claim_evidence.get("score", 0.0))
    evidence_label = claim_evidence.get("label")

    if evidence_label == "misinformation" and evidence_score >= 0.90:
        return max(hybrid_score, 0.72)

    if evidence_label == "accurate" and evidence_score <= 0.15:
        return min(hybrid_score, 0.28)

    return hybrid_score


def apply_external_evidence_override(hybrid_score, external_evidence):
    if not external_evidence or not external_evidence.get("available"):
        return hybrid_score

    stance = external_evidence.get("stance")
    evidence_score = float(external_evidence.get("score", 0.5))

    if stance == "external_evidence_contradicts_claim" and evidence_score >= 0.80:
        return max(hybrid_score, 0.62)

    if stance == "external_evidence_supports_claim" and evidence_score <= 0.25:
        return min(hybrid_score, 0.38)

    return hybrid_score


def get_final_label(hybrid_score, threshold=0.5):
    if hybrid_score >= threshold:
        return "misinformation"

    return "accurate"


def run_hybrid_fusion(
    text,
    bert_misinformation_probability,
    domain,
    entities,
    lime_explanation,
    graph_context=None,
    gat_probability=None,
    claim_evidence=None,
    external_evidence=None,
):
    graph_score = calculate_graph_score(
        text=text,
        domain=domain,
        entities=entities,
        lime_explanation=lime_explanation,
    )

    if graph_context:
        graph_context_score = graph_context.get("graph_context_score", 0.0)
        graph_score = clamp(
            0.6 * graph_score
            + 0.4 * graph_context_score
        )

    if claim_evidence and claim_evidence.get("matched"):
        evidence_score = float(claim_evidence.get("score", 0.0))
        if claim_evidence.get("label") == "misinformation":
            graph_score = clamp(0.65 * graph_score + 0.35 * evidence_score)
        elif claim_evidence.get("label") == "accurate":
            graph_score = clamp(0.75 * graph_score + 0.25 * evidence_score)

    if external_evidence and external_evidence.get("available"):
        external_score = float(external_evidence.get("score", 0.5))
        graph_score = clamp(0.70 * graph_score + 0.30 * external_score)

    hybrid_score = calculate_hybrid_score(
        bert_misinformation_probability=bert_misinformation_probability,
        graph_score=graph_score,
        gat_probability=gat_probability,
        claim_evidence=claim_evidence,
        external_evidence=external_evidence,
    )

    hybrid_score = apply_claim_evidence_override(
        hybrid_score=hybrid_score,
        claim_evidence=claim_evidence,
    )

    hybrid_score = apply_external_evidence_override(
        hybrid_score=hybrid_score,
        external_evidence=external_evidence,
    )

    final_label = get_final_label(hybrid_score)

    return {
        "graph_score": graph_score,
        "hybrid_score": hybrid_score,
        "final_label": final_label,
        "graph_context": graph_context or {},
        "gat_probability": gat_probability,
        "claim_evidence": claim_evidence or {},
        "external_evidence": external_evidence or {},
    }
