import os
from functools import lru_cache

import torch
from django.conf import settings
from transformers import BertForSequenceClassification, BertTokenizerFast


DOMAIN_LABEL_TO_ID = {
    "Healthcare": 0,
    "Political": 1,
    "Education": 2,
    "General": 3,
}

DOMAIN_ID_TO_LABEL = {
    value: key
    for key, value in DOMAIN_LABEL_TO_ID.items()
}


DOMAIN_KEYWORDS = {
    "Healthcare": [
        "covid", "vaccine", "vaccination", "virus", "disease", "doctor",
        "clinical", "trial", "mask", "who", "fda", "medicine", "health",
        "pandemic", "sick", "illness", "infection", "symptoms", "hospital",
    ],
    "Political": [
        "election", "government", "president", "minister", "policy",
        "party", "vote", "parliament", "senator", "congress",
    ],
    "Education": [
        "school", "university", "student", "teacher", "exam", "college",
        "curriculum", "education", "classroom", "campus",
    ],
}


def get_domain_model_dir():
    return os.path.join(
        settings.BASE_DIR,
        "mlmodel",
        "saved_models",
        "domain_classifier",
    )


def keyword_domain_fallback(text):
    lower_text = text.lower()

    for domain, keywords in DOMAIN_KEYWORDS.items():
        if any(keyword in lower_text for keyword in keywords):
            return {
                "domain": domain,
                "confidence": 1.0,
                "source": "keyword_fallback",
            }

    return {
        "domain": "General",
        "confidence": 1.0,
        "source": "keyword_fallback",
    }


@lru_cache(maxsize=1)
def load_domain_model():
    model_dir = get_domain_model_dir()

    if not os.path.exists(model_dir):
        return None

    tokenizer = BertTokenizerFast.from_pretrained(model_dir)
    model = BertForSequenceClassification.from_pretrained(model_dir)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    model.eval()

    return tokenizer, model, device


def classify_domain(text):
    loaded = load_domain_model()

    if loaded is None:
        return keyword_domain_fallback(text)

    tokenizer, model, device = loaded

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

    return {
        "domain": DOMAIN_ID_TO_LABEL[predicted_id],
        "confidence": confidence,
        "source": "bert_domain_classifier",
        "probabilities": {
            DOMAIN_ID_TO_LABEL[index]: probabilities[0][index].item()
            for index in DOMAIN_ID_TO_LABEL
        },
    }
