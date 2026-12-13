"""The LinkML ontology: one source for extraction models, rule terms and the agent's world model."""

from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[3] / "ontology" / "oracle.yaml"
MODELS = Path(__file__).with_name("models.py")


def generate_models() -> str:
    from linkml.generators.pydanticgen import PydanticGenerator

    # The generator embeds the schema's absolute path; keep it repo-relative so every checkout generates the same file.
    root = SCHEMA.parents[1]
    return PydanticGenerator(str(SCHEMA)).serialize().replace(f"{root}/", "")


def write_models() -> None:
    MODELS.write_text(generate_models())
