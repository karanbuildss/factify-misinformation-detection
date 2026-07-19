from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from django.conf import settings


MIS_NAMESPACE = "http://cair-nepal.org/ontology/misinformation#"
DEFAULT_ONTOLOGY_FILENAME = "misinformation_ontology (1).ttl"


FACTIFY_REQUIRED_CLASSES = {
    "SocialMediaPost",
    "Claim",
    "InformationLabel",
    "Domain",
    "PoliticalDomain",
    "EducationalDomain",
    "HealthcareDomain",
    "GeneralDomain",
    "MLModel",
    "BERTModel",
    "GATModel",
    "XAIExplanation",
    "LIMEExplanation",
    "SHAPExplanation",
    "ClaimEvidence",
    "ExternalEvidence",
    "HybridFusion",
    "NamedEntity",
}

FACTIFY_REQUIRED_OBJECT_PROPERTIES = {
    "hasClaim",
    "belongsToDomain",
    "hasInformationLabel",
    "mentionsEntity",
    "generatedBy",
    "explainedBy",
    "hasClaimEvidence",
    "checkedAgainst",
    "hasFusionDecision",
    "usesTextModel",
    "usesGraphModel",
    "usesClaimEvidence",
    "usesExternalEvidence",
}

FACTIFY_REQUIRED_DATATYPE_PROPERTIES = {
    "labelValue",
    "annotationConfidence",
    "predictedLabel",
    "accurateProbability",
    "misinformationProbability",
    "explanationMethod",
    "explanationPayload",
    "claimEvidenceScore",
    "externalEvidenceScore",
    "evidenceStance",
    "graphScore",
    "gatProbability",
    "hybridScore",
    "finalLabel",
}

TERM_BLOCK_RE = re.compile(
    r"(?ms)^mis:(?P<name>[A-Za-z][A-Za-z0-9_]*)\s*\n"
    r"(?P<body>.*?)(?=\n(?:mis:|#|\[)|\Z)"
)


@dataclass(frozen=True)
class OntologyTerm:
    name: str
    uri: str
    term_type: str
    label: str = ""
    comment: str = ""
    domain: str = ""
    range: str = ""
    parents: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class OntologySchema:
    path: Path
    classes: dict[str, OntologyTerm]
    object_properties: dict[str, OntologyTerm]
    datatype_properties: dict[str, OntologyTerm]
    metadata: dict[str, str]

    @property
    def total_terms(self) -> int:
        return (
            len(self.classes)
            + len(self.object_properties)
            + len(self.datatype_properties)
        )

    def has_class(self, name: str) -> bool:
        return name in self.classes

    def has_property(self, name: str) -> bool:
        return name in self.object_properties or name in self.datatype_properties

    def get_property(self, name: str) -> OntologyTerm | None:
        return self.object_properties.get(name) or self.datatype_properties.get(name)


def get_default_ontology_path() -> Path:
    """Return the repository-level TTL path used by Factify."""

    base_dir = Path(settings.BASE_DIR)
    candidates = [
        base_dir / DEFAULT_ONTOLOGY_FILENAME,
        base_dir.parent / DEFAULT_ONTOLOGY_FILENAME,
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return candidates[-1]


@lru_cache(maxsize=4)
def load_ontology_schema(path: str | Path | None = None) -> OntologySchema:
    """Load the TTL ontology into a lightweight schema object.

    Factify does not need full OWL reasoning at runtime. This service extracts
    the ontology classes and properties that our Django/Neo4j mapping must
    respect. The parser intentionally focuses on named `mis:` terms so it works
    without requiring a heavy semantic-web stack during tests.
    """

    ontology_path = Path(path) if path else get_default_ontology_path()

    if not ontology_path.exists():
        raise FileNotFoundError(f"Ontology TTL file not found: {ontology_path}")

    text = ontology_path.read_text(encoding="utf-8")
    classes: dict[str, OntologyTerm] = {}
    object_properties: dict[str, OntologyTerm] = {}
    datatype_properties: dict[str, OntologyTerm] = {}

    for match in TERM_BLOCK_RE.finditer(text):
        name = match.group("name")
        body = match.group("body")
        term_type = _detect_term_type(body)

        if not term_type:
            continue

        term = OntologyTerm(
            name=name,
            uri=f"{MIS_NAMESPACE}{name}",
            term_type=term_type,
            label=_extract_literal(body, "rdfs:label"),
            comment=_extract_literal(body, "rdfs:comment"),
            domain=_extract_resource(body, "rdfs:domain"),
            range=_extract_resource(body, "rdfs:range"),
            parents=tuple(_extract_resources(body, "rdfs:subClassOf")),
        )

        if term_type == "class":
            classes[name] = term
        elif term_type == "object_property":
            object_properties[name] = term
        elif term_type == "datatype_property":
            datatype_properties[name] = term

    return OntologySchema(
        path=ontology_path,
        classes=classes,
        object_properties=object_properties,
        datatype_properties=datatype_properties,
        metadata=_extract_metadata(text),
    )


def validate_factify_runtime_mapping(
    schema: OntologySchema | None = None,
) -> dict[str, list[str]]:
    """Check whether the ontology supports Factify's runtime KG concepts."""

    ontology = schema or load_ontology_schema()

    missing_classes = sorted(
        name for name in FACTIFY_REQUIRED_CLASSES if not ontology.has_class(name)
    )
    missing_object_properties = sorted(
        name
        for name in FACTIFY_REQUIRED_OBJECT_PROPERTIES
        if name not in ontology.object_properties
    )
    missing_datatype_properties = sorted(
        name
        for name in FACTIFY_REQUIRED_DATATYPE_PROPERTIES
        if name not in ontology.datatype_properties
    )

    return {
        "missing_classes": missing_classes,
        "missing_object_properties": missing_object_properties,
        "missing_datatype_properties": missing_datatype_properties,
    }


def build_ontology_quality_report(
    schema: OntologySchema | None = None,
) -> dict[str, object]:
    """Return a compact report for tests, docs, or future admin commands."""

    ontology = schema or load_ontology_schema()
    validation = validate_factify_runtime_mapping(ontology)
    missing_total = sum(len(values) for values in validation.values())

    return {
        "path": str(ontology.path),
        "title": ontology.metadata.get("title", ""),
        "classes": len(ontology.classes),
        "object_properties": len(ontology.object_properties),
        "datatype_properties": len(ontology.datatype_properties),
        "total_terms": ontology.total_terms,
        "is_factify_ready": missing_total == 0,
        "validation": validation,
    }


def get_term_table(
    schema: OntologySchema | None = None,
    term_names: Iterable[str] | None = None,
) -> list[dict[str, str]]:
    """Return ontology terms as serializable dictionaries for UI/report use."""

    ontology = schema or load_ontology_schema()
    names = set(term_names or [])
    terms = {
        **ontology.classes,
        **ontology.object_properties,
        **ontology.datatype_properties,
    }

    selected_terms = (
        {name: term for name, term in terms.items() if name in names}
        if names
        else terms
    )

    return [
        {
            "name": term.name,
            "type": term.term_type,
            "label": term.label,
            "domain": term.domain,
            "range": term.range,
            "comment": term.comment,
            "uri": term.uri,
        }
        for term in sorted(selected_terms.values(), key=lambda item: item.name)
    ]


def _detect_term_type(body: str) -> str:
    if "owl:Class" in body:
        return "class"
    if "owl:ObjectProperty" in body:
        return "object_property"
    if "owl:DatatypeProperty" in body:
        return "datatype_property"
    return ""


def _extract_literal(body: str, predicate: str) -> str:
    pattern = re.compile(
        rf'{re.escape(predicate)}\s+"(?P<value>.*?)"(?:\^\^xsd:string)?',
        re.DOTALL,
    )
    match = pattern.search(body)
    if not match:
        return ""
    return " ".join(match.group("value").split())


def _extract_resource(body: str, predicate: str) -> str:
    resources = _extract_resources(body, predicate)
    return resources[0] if resources else ""


def _extract_resources(body: str, predicate: str) -> list[str]:
    pattern = re.compile(rf"{re.escape(predicate)}\s+(?P<value>[^;\n]+)")
    resources = []

    for match in pattern.finditer(body):
        resources.append(_local_name(match.group("value").strip()))

    return resources


def _local_name(value: str) -> str:
    value = value.strip().strip(".,;")
    if value.startswith("<") and value.endswith(">"):
        return value[1:-1]
    if ":" in value:
        return value.split(":", 1)[1]
    return value


def _extract_metadata(text: str) -> dict[str, str]:
    return {
        "title": _extract_literal(text, "dc:title"),
        "description": _extract_literal(text, "dc:description"),
        "version": _extract_literal(text, "owl:versionInfo"),
    }
