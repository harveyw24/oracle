"""Background prose for long synthetic documents, committed under `corpus/<product>.json`.

The prose carries no checkable facts. Every fact a check reads is inserted by the renderer from Document.facts,
so a screen rejects passages that mention dates, versions, labs, equipment or oversight bodies. The committed files
were written once with ollama:qwen3.5:9b; dataset generation only reads them and needs no model. Authoring is the
record of how they were made and is not rerun by generation:

    uv run python -m oracle.synth.corpus [--model ollama:qwen3.5:9b | claude:claude-haiku-5-5 | codex:...]

It fills only the sections a product's file lacks.
"""

import argparse
import json
import re
import sys
from functools import cache
from pathlib import Path

from pydantic import BaseModel

from oracle.llm import LLM, Ollama, connect
from oracle.synth.world import INDICATIONS

ROOT = Path(__file__).parent / "corpus"
DEFAULT_MODEL = "ollama:qwen3.5:9b"

SECTIONS = {
    "background": "Background on the disease: epidemiology, pathophysiology and unmet medical need. 4 paragraphs.",
    "rationale": "Scientific rationale for {product} (mechanism of action) and for the placebo-controlled design. "
    "3 paragraphs.",
    "objectives": "Primary, secondary and exploratory objectives with their endpoints. 4 paragraphs.",
    "design": "Overall study design: randomization, blinding, treatment period, follow-up and study stopping "
    "rules. 3 paragraphs.",
    "inclusion": "Inclusion criteria. 9 items, each one sentence.",
    "exclusion": "Exclusion criteria. 12 items, each one sentence.",
    "treatment": "Study treatment: dosage form, dose, administration, packaging, blinding and compliance. "
    "3 paragraphs.",
    "prohibited": "Prohibited and permitted concomitant medications and rescue therapy. 3 paragraphs.",
    "efficacy": "Efficacy assessments and how they are performed. 4 paragraphs.",
    "safety": "Definitions of adverse events and serious adverse events, severity grading, causality and "
    "follow-up. 4 paragraphs.",
    "statistics": "Sample size justification, analysis populations, primary analysis, handling of missing data "
    "and interim analysis. 4 paragraphs.",
    "data": "Data handling, source documents, monitoring, record retention and data protection. 3 paragraphs.",
    "nonclinical": "Investigator's Brochure: summary of nonclinical pharmacology, pharmacokinetics and "
    "toxicology of {product}. 5 paragraphs.",
    "clinical": "Investigator's Brochure: summary of prior clinical experience with {product}, including "
    "pharmacokinetics, efficacy signals and the most common adverse reactions. 5 paragraphs.",
    "consent_purpose": "Informed consent form, written at an 8th-grade reading level: why the study is being "
    "done and what taking part involves. 3 paragraphs.",
    "consent_risks": "Informed consent form, 8th-grade reading level: risks and discomforts, possible benefits "
    "and alternatives to taking part. 4 paragraphs.",
    "consent_rights": "Informed consent form, 8th-grade reading level: costs, payment, compensation for injury, "
    "confidentiality and the right to withdraw. 4 paragraphs.",
    "benefit_risk": "Benefit-risk assessment for participants in the study. 3 paragraphs.",
    "discontinuation": "Stopping study treatment and withdrawal of participants from the study. 3 paragraphs.",
    "pregnancy": "Contraception requirements, pregnancy testing and reporting of pregnancy. 3 paragraphs.",
    "unblinding": "Maintaining the blind and emergency unblinding. 2 paragraphs.",
    "quality": "Quality assurance and quality control, audits and inspections. 3 paragraphs.",
    "ethics_conduct": "Ethical conduct of the study and protection of participants. 3 paragraphs.",
    "publication": "Publication policy and use of study results. 2 paragraphs.",
    "ib_properties": "Investigator's Brochure: physical, chemical and pharmaceutical properties and formulation of "
    "{product}. 3 paragraphs.",
    "ib_guidance": "Investigator's Brochure: guidance for investigators on managing risks and monitoring "
    "participants taking {product}. 3 paragraphs.",
    "consent_alternatives": "Informed consent form, 8th-grade reading level: other treatments you could choose "
    "instead of taking part. 2 paragraphs.",
    "consent_injury": "Informed consent form, 8th-grade reading level: what happens if you are injured because of "
    "the study. 2 paragraphs.",
    "consent_privacy": "Informed consent form, 8th-grade reading level: how your health information will be used "
    "and shared (privacy authorization). 4 paragraphs.",
    "consent_pregnancy": "Informed consent form, 8th-grade reading level: pregnancy, breastfeeding and birth "
    "control during the study. 2 paragraphs.",
    "consent_samples": "Informed consent form, 8th-grade reading level: how your blood samples will be used and "
    "what happens to leftover samples. 2 paragraphs.",
    "consent_new_information": "Informed consent form, 8th-grade reading level: you will be told about new "
    "information that could change your mind about staying in the study. 2 paragraphs.",
}

SYSTEM = (
    "You write realistic passages for clinical trial documents. Write in the formal register of a sponsor "
    "protocol. Refer to the investigational product only as {product}. Never mention: any date, month or year; "
    "any document version or amendment; any laboratory, lab test vendor or testing facility; any piece of "
    "equipment or device; any IRB, ethics committee, FDA form, regulatory agency or named person. "
    "Do not invent named organizations. Do not use headings or numbering."
)

FORBIDDEN = re.compile(
    r"\b(19|20)\d\d\b|january|february|march|april|june|july|august|september|october|november|december"
    r"|version|amendment|laborator|\blab\b|\birb\b|institutional review|ethics committee|1572|\bfda\b"
    r"|centrifug|freezer|refrigerat|\bscale\b|infusion pump|\becg\b|electrocardiog|monitor\b|calibrat",
    re.IGNORECASE,
)


class Passage(BaseModel):
    paragraphs: list[str]


def write_passage(llm: LLM, indication: str, instruction: str) -> list[str]:
    prompt = f"Study population: adults with {indication}.\nWrite: {instruction}"
    for attempt in range(4):
        if isinstance(llm, Ollama):
            llm.temperature = 0.3 * attempt
        passage = Passage.model_validate(llm.generate(SYSTEM, prompt, Passage.model_json_schema()))
        kept = [p.strip() for p in passage.paragraphs if p.strip() and not FORBIDDEN.search(p)]
        if len(kept) >= max(2, len(passage.paragraphs) - 1):
            return kept
    return kept


def build_corpus(model: str = DEFAULT_MODEL) -> None:
    llm = connect(model)
    if isinstance(llm, Ollama):
        llm.num_ctx = 8192
    ROOT.mkdir(exist_ok=True)
    for code, indication in INDICATIONS:
        path = ROOT / f"{code}.json"
        corpus = json.loads(path.read_text()) if path.exists() else {}
        for name, instruction in SECTIONS.items():
            if name not in corpus:
                corpus[name] = write_passage(llm, indication, instruction)
                path.write_text(json.dumps(corpus, indent=1))
                print(code, name, len(corpus[name]), file=sys.stderr)


@cache
def passages(product: str) -> dict[str, list[str]]:
    path = ROOT / f"{product}.json"
    return json.loads(path.read_text()) if path.exists() else {}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Author the passages missing from the committed corpus.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="provider:model, e.g. ollama:qwen3.5:9b or claude:...")
    build_corpus(parser.parse_args().model)
