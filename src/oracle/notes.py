"""What the extractor says about its own reading: a value it could not find, read or place. Notes sit beside the facts,
for the agent to weigh; no rule reads them."""

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

NOTES_DESCRIPTION = (
    "Leave empty when everything was read cleanly. Add a note only where a value is absent, unreadable, open to "
    "two readings, or printed in a form the schema does not fit"
)

NOTES_NOTE = (
    "The extractor's own remarks on what it could not find, read or place. Check the page; they decide no finding."
)


class Note(BaseModel):
    field: str = Field(description="Path of the field, e.g. signature.signed_date or entries.2.start_date")
    kind: Literal["missing", "illegible", "ambiguous", "unexpected_format"]
    quote: str = Field("", description="Short verbatim text from the page; empty when the value is missing")


def with_notes(schema: dict) -> dict:
    schema["$defs"] = {**schema.get("$defs", {}), "Note": Note.model_json_schema()}
    schema["properties"]["notes"] = {
        "type": "array",
        "items": {"$ref": "#/$defs/Note"},
        "description": NOTES_DESCRIPTION,
    }
    return schema


def take_notes(answer: dict) -> list[Note]:
    """Remove the notes from a model answer. A malformed note is dropped: notes never decide a read."""
    raw = answer.pop("notes", None)
    notes = []
    for item in raw if isinstance(raw, list) else []:
        try:
            notes.append(Note.model_validate(item))
        except ValidationError:
            continue
    return notes
