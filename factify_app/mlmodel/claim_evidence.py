from functools import lru_cache

import spacy


CLAIM_THEMES = [
    {
        "theme": "vaccine_dna_alteration",
        "label": "misinformation",
        "score": 0.95,
        "required_any": [
            ["vaccine", "vaccines", "vaccination", "booster", "shot", "jab"],
        ],
        "concept_groups": [
            ["dna", "gene", "genes", "genetic", "genome", "code"],
            ["change", "alter", "modify", "rewrite", "reprogram", "program"],
        ],
        "explanation": "Known false health claim: COVID vaccines do not alter human DNA or rewrite genetic code.",
    },
    {
        "theme": "vaccine_microchip_tracking",
        "label": "misinformation",
        "score": 0.97,
        "required_any": [
            ["vaccine", "vaccines", "vaccination", "booster", "shot", "jab"],
        ],
        "concept_groups": [
            ["microchip", "chip", "nanobot", "nanotechnology"],
            ["track", "tracking", "surveillance", "monitor"],
        ],
        "explanation": "Known false health claim: vaccines do not contain microchips for tracking people.",
    },
    {
        "theme": "vaccine_infertility_claim",
        "label": "misinformation",
        "score": 0.90,
        "required_any": [
            ["vaccine", "vaccines", "vaccination", "booster", "shot", "jab"],
        ],
        "concept_groups": [
            ["infertility", "sterile", "fertility", "reproduction"],
            ["cause", "make", "lead", "damage"],
        ],
        "explanation": "Known false health claim theme: vaccine infertility claims require strong evidence and are commonly used in misinformation.",
    },
    {
        "theme": "dangerous_fake_cure",
        "label": "misinformation",
        "score": 0.96,
        "required_any": [
            ["covid", "virus", "infection", "disease"],
        ],
        "concept_groups": [
            ["bleach", "chlorine", "disinfectant"],
            ["cure", "treat", "drink", "inject"],
        ],
        "explanation": "Known dangerous misinformation theme: bleach or disinfectant is not a safe treatment for COVID or viral disease.",
    },
    {
        "theme": "trusted_vaccine_safety_statement",
        "label": "accurate",
        "score": 0.10,
        "required_any": [
            ["who", "world health organization", "fda", "clinical", "trial", "trials"],
        ],
        "concept_groups": [
            ["vaccine", "vaccines", "vaccination"],
            ["safety", "effective", "effectiveness", "reduce", "severe"],
        ],
        "explanation": "Trusted-health statement pattern: the text refers to institutional review, clinical trials, or vaccine safety/effectiveness.",
    },
]


@lru_cache(maxsize=1)
def load_nlp():
    try:
        return spacy.load("en_core_web_sm")
    except OSError:
        return spacy.blank("en")


def normalize_text(text):
    return " ".join(text.lower().split())


def get_terms(text):
    normalized_text = normalize_text(text)
    nlp = load_nlp()
    doc = nlp(text)

    terms = set()
    for token in doc:
        if token.is_space or token.is_punct:
            continue
        terms.add(token.text.lower())
        if token.lemma_:
            terms.add(token.lemma_.lower())

    try:
        for chunk in doc.noun_chunks:
            terms.add(chunk.text.lower())
    except ValueError:
        pass

    return normalized_text, terms


def has_any(options, normalized_text, terms):
    for option in options:
        option = option.lower()
        if option in terms or option in normalized_text:
            return True
    return False


def theme_matches(theme, normalized_text, terms):
    for group in theme["required_any"]:
        if not has_any(group, normalized_text, terms):
            return False

    matched_groups = []
    for group in theme["concept_groups"]:
        if has_any(group, normalized_text, terms):
            matched_groups.append(group)

    return len(matched_groups) == len(theme["concept_groups"])


def detect_claim_evidence(text):
    normalized_text, terms = get_terms(text)
    matches = []

    for theme in CLAIM_THEMES:
        if theme_matches(theme, normalized_text, terms):
            matches.append(
                {
                    "theme": theme["theme"],
                    "label": theme["label"],
                    "score": theme["score"],
                    "explanation": theme["explanation"],
                }
            )

    if not matches:
        return {
            "matched": False,
            "score": 0.0,
            "label": "",
            "theme": "",
            "explanation": "No trusted claim-evidence rule matched this input.",
            "matches": [],
        }

    strongest = max(matches, key=lambda item: item["score"])

    return {
        "matched": True,
        "score": strongest["score"],
        "label": strongest["label"],
        "theme": strongest["theme"],
        "explanation": strongest["explanation"],
        "matches": matches,
    }
