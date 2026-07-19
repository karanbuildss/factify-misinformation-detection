import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


FALSE_RATING_WORDS = [
    "false",
    "misleading",
    "incorrect",
    "fake",
    "pants on fire",
    "mostly false",
    "partly false",
]

TRUE_RATING_WORDS = [
    "true",
    "correct",
    "accurate",
    "mostly true",
]


REALITY_SUPPORT_CUES = [
    "not fake",
    "not false",
    "not a hoax",
    "not hoax",
    "not staged",
    "not fabricated",
    "real",
    "genuine",
    "actually happened",
    "did happen",
    "was not staged",
]


FALSE_CLAIM_CUES = [
    "fake",
    "false",
    "hoax",
    "staged",
    "fabricated",
    "not real",
    "never happened",
    "did not happen",
    "didn't happen",
    "conspiracy",
]


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "for",
    "from",
    "has",
    "have",
    "in",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "them",
    "they",
    "this",
    "to",
    "was",
    "were",
    "with",
}

DIRECT_EVIDENCE_THRESHOLD = 0.45


def retrieve_external_evidence(claim_text, domain=None, timeout=8):
    evidence = {
        "available": False,
        "query": claim_text,
        "score": 0.5,
        "stance": "unverified",
        "summary": "No external evidence was retrieved.",
        "sources": [],
        "errors": [],
    }

    fact_check_evidence = search_google_fact_check(claim_text, timeout=timeout)
    evidence["sources"].extend(fact_check_evidence["sources"])
    evidence["errors"].extend(fact_check_evidence["errors"])

    if domain == "Healthcare":
        who_evidence = search_who_factsheets(claim_text, timeout=timeout)
        evidence["sources"].extend(who_evidence["sources"])
        evidence["errors"].extend(who_evidence["errors"])

    evidence["available"] = bool(evidence["sources"])
    evidence["score"], evidence["stance"] = calculate_evidence_score(
        evidence["sources"]
    )
    evidence["summary"] = build_evidence_summary(evidence)

    return evidence


def search_google_fact_check(claim_text, timeout=8):
    api_key = os.getenv("GOOGLE_FACT_CHECK_API_KEY", "").strip()

    if not api_key:
        return {
            "sources": [],
            "errors": ["Google Fact Check API key is not configured."],
        }

    params = urlencode(
        {
            "query": claim_text,
            "key": api_key,
            "languageCode": "en",
        }
    )
    url = f"https://factchecktools.googleapis.com/v1alpha1/claims:search?{params}"
    payload, error = fetch_json(url, timeout=timeout)

    if error:
        return {
            "sources": [],
            "errors": [error],
        }

    sources = []
    for claim in payload.get("claims", [])[:3]:
        claim_text_result = claim.get("text", "")
        claimant = claim.get("claimant", "")

        for review in claim.get("claimReview", [])[:2]:
            publisher = review.get("publisher", {})
            textual_rating = review.get("textualRating", "")
            title = review.get("title") or claim_text_result[:80]
            stance, relevance_score = align_rating_with_input_claim(
                rating=textual_rating,
                input_claim=claim_text,
                matched_claim=claim_text_result,
                review_title=title,
            )
            sources.append(
                {
                    "source_type": "Google Fact Check",
                    "title": title,
                    "publisher": publisher.get("name", "Fact-check publisher"),
                    "url": review.get("url", ""),
                    "rating": textual_rating,
                    "claimant": claimant,
                    "matched_claim": claim_text_result,
                    "stance": stance,
                    "relevance_score": relevance_score,
                }
            )

    return {
        "sources": sources,
        "errors": [],
    }


def search_who_factsheets(claim_text, timeout=8):
    base_url = os.getenv(
        "WHO_FACTSHEETS_URL",
        "https://www.who.int/api/hubs/factsheets",
    ).strip()

    important_terms = extract_search_terms(claim_text)
    if not important_terms:
        return {
            "sources": [],
            "errors": [],
        }

    query = important_terms[0]
    url = f"{base_url}?$filter=contains(Title,'{quote(query)}')"
    payload, error = fetch_json(url, timeout=timeout)

    if error:
        return {
            "sources": [],
            "errors": [error],
        }

    items = payload.get("value", payload if isinstance(payload, list) else [])
    sources = []

    for item in items[:3]:
        title = item.get("Title") or item.get("title") or "WHO fact sheet"
        url_name = item.get("UrlName") or item.get("urlName") or ""
        item_url = (
            f"https://www.who.int/news-room/fact-sheets/detail/{url_name}"
            if url_name
            else "https://www.who.int/news-room/fact-sheets"
        )
        summary = (
            item.get("Summary")
            or item.get("summary")
            or item.get("Overview")
            or "WHO fact sheet related to the detected healthcare topic."
        )

        sources.append(
            {
                "source_type": "WHO Fact Sheet",
                "title": title,
                "publisher": "World Health Organization",
                "url": item_url,
                "rating": "related public-health evidence",
                "claimant": "",
                "matched_claim": str(summary)[:240],
                "stance": "related",
            }
        )

    return {
        "sources": sources,
        "errors": [],
    }


def fetch_json(url, timeout=8):
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "FactifyEvidenceRetrieval/1.0",
        },
    )

    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8")), ""
    except HTTPError as error:
        return {}, f"Evidence request failed with HTTP {error.code}."
    except URLError as error:
        return {}, f"Evidence request failed: {error.reason}."
    except TimeoutError:
        return {}, "Evidence request timed out."
    except json.JSONDecodeError:
        return {}, "Evidence source returned non-JSON data."


def classify_rating(rating):
    rating_text = (rating or "").lower()

    if any(word in rating_text for word in FALSE_RATING_WORDS):
        return "contradicts_claim"

    if any(word in rating_text for word in TRUE_RATING_WORDS):
        return "supports_claim"

    return "reviewed"


def normalize_for_polarity(text):
    return " ".join((text or "").lower().replace("-", " ").split())


def infer_claim_polarity(text):
    normalized_text = normalize_for_polarity(text)

    if not normalized_text:
        return 0

    if any(cue in normalized_text for cue in REALITY_SUPPORT_CUES):
        return 1

    if any(cue in normalized_text for cue in FALSE_CLAIM_CUES):
        return -1

    return 0


def flip_stance(stance):
    if stance == "contradicts_claim":
        return "supports_claim"

    if stance == "supports_claim":
        return "contradicts_claim"

    return stance


def claim_tokens(text):
    return {
        token
        for token in re.findall(r"[a-z0-9]+", (text or "").lower())
        if len(token) >= 3 and token not in STOPWORDS
    }


def calculate_claim_relevance(input_claim, candidate_text):
    input_tokens = claim_tokens(input_claim)
    candidate_tokens = claim_tokens(candidate_text)

    if not input_tokens or not candidate_tokens:
        return 0.0

    overlap = input_tokens & candidate_tokens
    recall_overlap = len(overlap) / len(input_tokens)
    jaccard_overlap = len(overlap) / len(input_tokens | candidate_tokens)

    return max(recall_overlap, jaccard_overlap)


def align_rating_with_input_claim(
    rating,
    input_claim,
    matched_claim,
    review_title="",
):
    stance = classify_rating(rating)
    relevance_score = max(
        calculate_claim_relevance(input_claim, matched_claim),
        calculate_claim_relevance(input_claim, review_title),
    )

    if stance not in ["contradicts_claim", "supports_claim"]:
        return stance, relevance_score

    if relevance_score < DIRECT_EVIDENCE_THRESHOLD:
        return "reviewed", relevance_score

    input_polarity = infer_claim_polarity(input_claim)
    matched_polarity = (
        infer_claim_polarity(matched_claim)
        or infer_claim_polarity(review_title)
    )

    if input_polarity and matched_polarity and input_polarity != matched_polarity:
        return flip_stance(stance), relevance_score

    return stance, relevance_score


def calculate_evidence_score(sources):
    if not sources:
        return 0.5, "unverified"

    if any(source.get("stance") == "contradicts_claim" for source in sources):
        return 0.88, "external_evidence_contradicts_claim"

    if any(source.get("stance") == "supports_claim" for source in sources):
        return 0.18, "external_evidence_supports_claim"

    if any(source.get("source_type") == "WHO Fact Sheet" for source in sources):
        return 0.35, "related_authoritative_context"

    return 0.5, "reviewed_but_unclear"


def build_evidence_summary(evidence):
    if not evidence["available"]:
        return "No matching Google Fact Check or WHO evidence was found in realtime."

    source_names = sorted(
        {
            source.get("source_type", "External evidence")
            for source in evidence["sources"]
        }
    )

    if evidence["stance"] == "external_evidence_contradicts_claim":
        return (
            "Realtime evidence retrieval found fact-check evidence that "
            "contradicts or rates a similar claim as false/misleading."
        )

    if evidence["stance"] == "external_evidence_supports_claim":
        return (
            "Realtime evidence retrieval found fact-check evidence that appears "
            "to support a similar claim."
        )

    return (
        "Realtime evidence retrieval found related context from "
        + ", ".join(source_names)
        + "."
    )


def extract_search_terms(text):
    words = [
        word.lower()
        for word in text.replace("-", " ").split()
        if len(word) >= 4
    ]

    priority_terms = [
        "vaccine",
        "covid",
        "pandemic",
        "virus",
        "health",
        "disease",
        "education",
        "election",
        "government",
    ]

    for term in priority_terms:
        if term in words:
            return [term]

    return words[:1]
