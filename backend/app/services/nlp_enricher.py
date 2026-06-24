"""NLP enrichment using spaCy -- free, deterministic, fast.

Pipeline: normalize -> spaCy tokenize/NER -> keyword-based intent classification.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

import spacy
from spacy.language import Language
from spacy.pipeline import EntityRuler

logger = logging.getLogger(__name__)


@dataclass
class EnrichedQuery:
    """Structured representation of a user question."""
    original: str
    normalized: str
    intent: str
    entities: dict[str, list[str]] = field(default_factory=dict)

    def has(self, label: str) -> bool:
        return bool(self.entities.get(label))

    def first(self, label: str) -> str | None:
        values = self.entities.get(label, [])
        return values[0] if values else None


# Common student shorthand. Extend freely.
ABBREVIATIONS: dict[str, str] = {
    "de": "data engineer",
    "swe": "software engineer",
    "sde": "software development engineer",
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "ds": "data scientist",
    "pm": "product manager",
    "yoe": "years of experience",
    "certs": "certifications",
    "cert": "certification",
    #"ctc": "compensation",
    #"lpa": "lakhs per annum",
    #"fresher": "entry level candidate",
}


# Career-domain entity patterns. The EntityRuler runs before spaCy's NER,
# so these always win over generic matches.
ENTITY_PATTERNS: list[dict] = [
    # Roles
    {"label": "ROLE", "pattern": [{"LOWER": "data"}, {"LOWER": "engineer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "data"}, {"LOWER": "scientist"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "data"}, {"LOWER": "analyst"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "software"}, {"LOWER": "engineer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "machine"}, {"LOWER": "learning"}, {"LOWER": "engineer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "product"}, {"LOWER": "manager"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "devops"}, {"LOWER": "engineer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "cloud"}, {"LOWER": "engineer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "frontend"}, {"LOWER": "developer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "backend"}, {"LOWER": "developer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "full"}, {"LOWER": "stack"}, {"LOWER": "developer"}]},
    {"label": "ROLE", "pattern": [{"LOWER": "business"}, {"LOWER": "analyst"}]},

    # Skills
    {"label": "SKILL", "pattern": [{"LOWER": {"IN": [
        "python", "java", "javascript", "typescript", "sql", "spark",
        "kafka", "airflow", "kubernetes", "docker", "aws", "azure", "gcp",
        "react", "angular", "vue", "tensorflow", "pytorch", "tableau",
        "powerbi", "excel", "hadoop", "snowflake", "databricks",
    ]}}]},

    # Certifications
    {"label": "CERT", "pattern": [
        {"LOWER": "aws"}, {"LOWER": "certified"}, {"IS_ALPHA": True, "OP": "+"}]},
    {"label": "CERT", "pattern": [
        {"LOWER": "azure"}, {"LOWER": {"IN": ["fundamentals", "associate", "expert"]}}]},
    {"label": "CERT", "pattern": [
        {"LOWER": "google"}, {"LOWER": "cloud"}, {"LOWER": "certified"}]},
    {"label": "CERT", "pattern": [{"LOWER": "pmp"}]},
    {"label": "CERT", "pattern": [
        {"LOWER": "cfa"}, {"LOWER": "level"}, {"IS_DIGIT": True, "OP": "?"}]},
    {"label": "CERT", "pattern": [{"LOWER": "scrum"}, {"LOWER": "master"}]},

    # Locations
    {"label": "LOCATION", "pattern": [{"LOWER": {"IN": [
        "bengaluru", "bangalore", "mumbai", "delhi", "hyderabad", "pune",
        "chennai", "kolkata", "gurgaon", "noida", "india", "usa", "uk",
        "canada", "australia", "germany", "singapore",
    ]}}]},

    # Timeframes
    {"label": "TIMEFRAME", "pattern": [{"LOWER": "last"}, {"LOWER": "year"}]},
    {"label": "TIMEFRAME", "pattern": [{"LOWER": "this"}, {"LOWER": "year"}]},
    {"label": "TIMEFRAME", "pattern": [{"LOWER": "previous"}, {"LOWER": "year"}]},
    {"label": "TIMEFRAME", "pattern": [{"LOWER": {"REGEX": r"^20\d{2}$"}}]},
    {"label": "TIMEFRAME", "pattern": [
        {"LOWER": "fy"}, {"LOWER": {"REGEX": r"^20\d{2}"}}]},
]


# Keyword-based intent classifier. Score is the count of matching keywords;
# the highest-scoring intent wins. Falls back to "general_advice".
INTENT_KEYWORDS: dict[str, list[str]] = {
    "career_statistics": [
        "how many", "number of", "applicants", "candidates", "applied",
        "openings", "vacancies", "hires", "demand",
    ],
    "salary_info": [
        "salary", "compensation", "ctc", "package", "pay", "earn", "lpa",
    ],
    "certification_guidance": [
        "certification", "certifications", "certified", "credentials",
    ],
    "skill_roadmap": [
        "skills", "learn", "roadmap", "prerequisites", "prepare for",
        "what should i know", "path to",
    ],
    "interview_prep": [
        "interview", "questions asked", "rounds", "hiring process",
        "selection process",
    ],
    "role_comparison": [
        "vs", "versus", "difference between", "compare", "better than",
    ],
    "resume_feedback": [
        "resume", "cv", "review my", "tailor", "ats",
    ],
}


def _classify_intent(text: str) -> str:
    text_lower = text.lower()
    scores: dict[str, int] = {}
    for intent, keywords in INTENT_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text_lower)
        if score:
            scores[intent] = score
    if not scores:
        return "general_advice"
    return max(scores, key=scores.get)


class CareerNLPEnricher:
    """Loads spaCy once, reuses across requests."""

    def __init__(self, model_name: str = "en_core_web_sm") -> None:
        logger.info("Loading spaCy model: %s", model_name)
        self._nlp: Language = spacy.load(model_name)
        if "entity_ruler" not in self._nlp.pipe_names:
            ruler: EntityRuler = self._nlp.add_pipe("entity_ruler", before="ner")
            ruler.add_patterns(ENTITY_PATTERNS)

    def _normalize(self, text: str) -> str:
        text = text.strip().lower()
        text = re.sub(r"\s+", " ", text)
        return " ".join(ABBREVIATIONS.get(tok, tok) for tok in text.split())

    def enrich(self, text: str) -> EnrichedQuery:
        if not text or not text.strip():
            raise ValueError("Cannot enrich empty text")

        normalized = self._normalize(text)
        doc = self._nlp(normalized)

        entities: dict[str, list[str]] = {}
        for ent in doc.ents:
            entities.setdefault(ent.label_.lower(), []).append(ent.text)

        # Deduplicate while preserving order
        for label in entities:
            seen: set[str] = set()
            entities[label] = [
                v for v in entities[label] if not (v in seen or seen.add(v))
            ]

        intent = _classify_intent(normalized)
        result = EnrichedQuery(
            original=text, normalized=normalized, intent=intent, entities=entities,
        )
        logger.debug("Enriched query: %s", result)
        return result
