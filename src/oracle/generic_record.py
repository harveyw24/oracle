"""What extraction reads from a document that has no dedicated type. It stays on the extraction side: the document's
facts remain `Other`, with the title as its description, so the shared fact model and every dataset are unchanged."""

import datetime

from pydantic import BaseModel, Field

from oracle.binder import normalize_signature
from oracle.documents import Other, Signature

DESCRIPTION = (
    "A document with no dedicated type, such as correspondence, a certificate, a roster, a schedule or a policy. "
    "Record what it is, who and what it names, its dates and signatures, and the requirements it states"
)


class NamedParty(BaseModel):
    name: str | None = Field(None, description="Name as printed")
    role: str | None = Field(
        None, description="Role or capacity the document gives this party, e.g. trainee, instructor, member, recipient"
    )


class LabelledDate(BaseModel):
    label: str | None = Field(
        None, description="What the date is, in a word or two: issued, effective, expires, completed, signed, version"
    )
    date: datetime.date | None = None


class GenericRecord(BaseModel):
    title: str | None = Field(None, description="The document's title or heading as printed")
    issuer: str | None = Field(None, description="Organization or person that issued or wrote the document")
    document_date: datetime.date | None = Field(
        None, description="The document's own date (dated, issued or letter date), not a date it mentions"
    )
    people: list[NamedParty] = Field(default_factory=list, description="People the document names, with their roles")
    organizations: list[NamedParty] = Field(
        default_factory=list, description="Organizations the document names other than the issuer, with their roles"
    )
    dates: list[LabelledDate] = Field(
        default_factory=list, description="Every date with a stated meaning, e.g. issued, effective, expires"
    )
    signatures: list[Signature] = Field(default_factory=list, description="Each signature field, signed or blank")
    requirements: list[str] = Field(
        default_factory=list, description="Requirements or rules the document states, each a short verbatim quote"
    )

    def normalized(self) -> GenericRecord:
        return self.model_copy(update={"signatures": [normalize_signature(s) for s in self.signatures]})

    def facts(self) -> Other:
        return Other(description=self.title)

    def names(self) -> list[tuple[str, str | None]]:
        """(name, role) for every party: people and signers, then the issuer and other organizations."""
        people = [(p.name, p.role) for p in self.people if p.name]
        signers = [(s.signer, "signer") for s in self.signatures if s.signer]
        issuer = [(self.issuer, "issuer")] if self.issuer else []
        return people + signers + issuer + [(o.name, o.role) for o in self.organizations if o.name]
