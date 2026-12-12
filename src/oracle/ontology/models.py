from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal
from enum import Enum
from typing import (
    Any,
    ClassVar,
    Literal,
    Optional,
    Union
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.12.0"
version = "None"


class ConfiguredBaseModel(BaseModel):
    model_config = ConfigDict(
        serialize_by_alias = True,
        validate_by_name = True,
        validate_assignment = True,
        validate_default = True,
        extra = "forbid",
        arbitrary_types_allowed = True,
        use_enum_values = True,
        strict = False,
    )





class LinkMLMeta(RootModel):
    root: dict[str, Any] = {}
    model_config = ConfigDict(frozen=True)

    def __getattr__(self, key:str):
        return getattr(self.root, key)

    def __getitem__(self, key:str):
        return self.root[key]

    def __setitem__(self, key:str, value):
        self.root[key] = value

    def __contains__(self, key:str) -> bool:
        return key in self.root


linkml_meta = LinkMLMeta({'default_prefix': 'oracle',
     'default_range': 'string',
     'description': 'Slice of the oracle ontology covering people, role slots, '
                    'delegation and training. The classes Address, NamedSite, '
                    'DelegationEntry, DelegationLog, TrainingRecord and '
                    'TrainingLog are the fact models the extractor fills. Events, '
                    'relations and requirements carry the terms the rules use.',
     'id': 'https://oracle.example/ontology',
     'imports': ['linkml:types'],
     'name': 'oracle',
     'prefixes': {'linkml': {'prefix_prefix': 'linkml',
                             'prefix_reference': 'https://w3id.org/linkml/'},
                  'oracle': {'prefix_prefix': 'oracle',
                             'prefix_reference': 'https://oracle.example/ontology/'}},
     'source_file': '/home/harveywang/Projects/oracle-ontology/ontology/oracle.yaml'} )

class Role(str, Enum):
    """
    Role a person holds on the delegation log.
    """
    principal_investigator = "principal_investigator"
    sub_investigator = "sub_investigator"
    coordinator = "coordinator"
    nurse = "nurse"
    pharmacist = "pharmacist"
    lab_technician = "lab_technician"
    other = "other"


class RoleSlotId(str, Enum):
    """
    Slots a site fills. The two unlisted-on-the-log slots are real roles that need not appear as delegates.
    """
    principal_investigator = "principal_investigator"
    """
    Principal Investigator
    """
    sub_investigator = "sub_investigator"
    """
    Sub-investigator
    """
    coordinator = "coordinator"
    """
    Study coordinator
    """
    nurse = "nurse"
    """
    Research nurse
    """
    pharmacist = "pharmacist"
    """
    Pharmacist / IP manager
    """
    lab_technician = "lab_technician"
    """
    Lab technician
    """
    lab_director = "lab_director"
    """
    Lab director
    """
    regulatory_coordinator = "regulatory_coordinator"
    """
    Regulatory coordinator
    """


class TaskCode(str, Enum):
    """
    Delegable study task, coded as printed on the delegation log legend.
    """
    A = "A"
    """
    Obtain informed consent
    """
    B = "B"
    """
    Determine eligibility
    """
    C = "C"
    """
    Medical history / physical exam
    """
    D = "D"
    """
    AE assessment and causality
    """
    E = "E"
    """
    Prescribe study drug
    """
    F = "F"
    """
    Review lab and ECG results
    """
    G = "G"
    """
    CRF completion
    """
    H = "H"
    """
    Query resolution
    """
    I = "I"
    """
    Regulatory file maintenance
    """
    J = "J"
    """
    Vital signs, weight and ECG
    """
    K = "K"
    """
    Specimen collection, processing and storage
    """
    L = "L"
    """
    Study drug administration
    """
    M = "M"
    """
    IP receipt, storage and accountability
    """
    N = "N"
    """
    Randomization / IWRS
    """
    O = "O"
    """
    Specimen shipping
    """


class RequirementId(str, Enum):
    """
    Requirements of this slice. Each one names who it applies to, its condition, and its time window. Tiers are not stated here: severity lives in CHECKS.
    """
    trainingFULL_STOPgcp_missing = "training.gcp_missing"
    """
    A GCP certificate is on file
    """
    trainingFULL_STOPgcp_expired = "training.gcp_expired"
    """
    GCP training has not lapsed
    """
    trainingFULL_STOPprotocol_missing = "training.protocol_missing"
    """
    Protocol training is recorded
    """
    trainingFULL_STOPprotocol_version_outdated = "training.protocol_version_outdated"
    """
    Protocol training is on the current version
    """
    trainingFULL_STOPafter_delegation_start = "training.after_delegation_start"
    """
    Training precedes delegated duties
    """
    trainingFULL_STOPbefore_irb_approval = "training.before_irb_approval"
    """
    Training on an amendment follows its IRB approval
    """
    delegationFULL_STOPpi_authorization_missing = "delegation.pi_authorization_missing"
    """
    The PI authorized the delegation entry
    """
    delegationFULL_STOPauthorized_after_start = "delegation.authorized_after_start"
    """
    The PI authorized before duties started
    """
    delegationFULL_STOPtask_outside_role = "delegation.task_outside_role"
    """
    Investigator-only tasks (D, E) are held only by investigators
    """
    delegationFULL_STOPlog_missing = "delegation.log_missing"
    """
    A delegation of authority log exists
    """



class Address(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    line: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Address']} })
    city: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Address']} })
    state: Optional[str] = Field(default=None, description="""Two-letter US state code""", json_schema_extra = { "linkml_meta": {'domain_of': ['Address']} })
    zip: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Address']} })


class NamedSite(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    name: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedSite',
                       'Person',
                       'Task',
                       'DelegationEntry',
                       'TrainingRecord']} })
    address: Optional[Address] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedSite']} })


class Person(ConfiguredBaseModel):
    """
    A human on the study, identified by a normalised name across documents.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedSite',
                       'Person',
                       'Task',
                       'DelegationEntry',
                       'TrainingRecord']} })
    roles: Optional[list[Role]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Person']} })


class RoleSlot(ConfiguredBaseModel):
    """
    A position the site fills, with cardinality and the tasks it may hold.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    id: RoleSlotId = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RoleSlot']} })
    minimum: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RoleSlot']} })
    maximum: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RoleSlot']} })
    on_1572: Optional[str] = Field(default=None, description="""Where the slot appears on Form FDA 1572""", json_schema_extra = { "linkml_meta": {'domain_of': ['RoleSlot']} })
    allowed_tasks: Optional[list[TaskCode]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RoleSlot']} })


class Study(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    protocol_number: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Study', 'ProtocolVersion', 'DelegationLog', 'TrainingLog']} })
    under_ind: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Study']} })
    site: Optional[NamedSite] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Study', 'DelegationLog']} })


class ProtocolVersion(ConfiguredBaseModel):
    """
    One version of the protocol. The version in force is the latest the IRB approved.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    protocol_number: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Study', 'ProtocolVersion', 'DelegationLog', 'TrainingLog']} })
    version: str = Field(default=..., description="""Version number only, e.g. '2.0'""", json_schema_extra = { "linkml_meta": {'domain_of': ['ProtocolVersion']} })
    version_date: Optional[date] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ProtocolVersion']} })


class Task(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    code: TaskCode = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Task']} })
    name: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedSite',
                       'Person',
                       'Task',
                       'DelegationEntry',
                       'TrainingRecord']} })
    investigator_only: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Task']} })


class DelegationEntry(ConfiguredBaseModel):
    """
    One row of the delegation log, delegating tasks to a person from a start date.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    name: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedSite',
                       'Person',
                       'Task',
                       'DelegationEntry',
                       'TrainingRecord']} })
    role: Optional[Role] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationEntry']} })
    tasks: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationEntry']} })
    start_date: Optional[date] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationEntry']} })
    end_date: Optional[date] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationEntry']} })
    staff_signed: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationEntry']} })
    pi_authorized: Optional[bool] = Field(default=None, description="""PI initials or authorization date present for this row""", json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationEntry']} })
    pi_authorized_on: Optional[date] = Field(default=None, description="""Date beside the PI's initials, if any""", json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationEntry']} })


class DelegationLog(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    doc_type: Optional[Literal["delegation_log"]] = Field(default="delegation_log", json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationLog', 'TrainingLog'],
         'equals_string': 'delegation_log',
         'ifabsent': 'string(delegation_log)'} })
    protocol_number: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Study', 'ProtocolVersion', 'DelegationLog', 'TrainingLog']} })
    site: Optional[NamedSite] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Study', 'DelegationLog']} })
    principal_investigator: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationLog']} })
    entries: Optional[list[DelegationEntry]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationLog', 'TrainingLog']} })


class TrainingRecord(ConfiguredBaseModel):
    """
    One person trained on one protocol version on one date.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'aliases': ['TrainingEntry'], 'from_schema': 'https://oracle.example/ontology'})

    name: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedSite',
                       'Person',
                       'Task',
                       'DelegationEntry',
                       'TrainingRecord']} })
    protocol_version: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TrainingRecord', 'TrainingCompleted', 'IrbApprovedVersion']} })
    training_date: Optional[date] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TrainingRecord']} })


class TrainingLog(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    doc_type: Optional[Literal["training_log"]] = Field(default="training_log", json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationLog', 'TrainingLog'],
         'equals_string': 'training_log',
         'ifabsent': 'string(training_log)'} })
    protocol_number: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Study', 'ProtocolVersion', 'DelegationLog', 'TrainingLog']} })
    entries: Optional[list[TrainingRecord]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationLog', 'TrainingLog']} })


class Event(ConfiguredBaseModel):
    """
    Something that happened on a date. Rules compare event dates against each other and against activation.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://oracle.example/ontology'})

    occurred_on: date = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })


class DelegationAuthorized(Event):
    """
    The PI authorizes a delegation entry. Date is pi_authorized_on.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    pi: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationAuthorized']} })
    entry: DelegationEntry = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationAuthorized', 'DutiesStarted', 'DutiesEnded']} })
    occurred_on: date = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })


class DutiesStarted(Event):
    """
    Delegated duties begin. Date is the entry start_date.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    entry: DelegationEntry = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationAuthorized', 'DutiesStarted', 'DutiesEnded']} })
    person: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DutiesStarted',
                       'DutiesEnded',
                       'TrainingCompleted',
                       'GcpCompleted']} })
    occurred_on: date = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })


class DutiesEnded(Event):
    """
    Delegated duties end. Date is the entry end_date. A person with ended duties is no longer on the delegation log.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    entry: DelegationEntry = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DelegationAuthorized', 'DutiesStarted', 'DutiesEnded']} })
    person: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DutiesStarted',
                       'DutiesEnded',
                       'TrainingCompleted',
                       'GcpCompleted']} })
    occurred_on: date = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })


class TrainingCompleted(Event):
    """
    A person completes protocol training on a protocol version. Date is training_date.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    person: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DutiesStarted',
                       'DutiesEnded',
                       'TrainingCompleted',
                       'GcpCompleted']} })
    protocol_version: ProtocolVersion = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['TrainingRecord', 'TrainingCompleted', 'IrbApprovedVersion']} })
    occurred_on: date = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })


class GcpCompleted(Event):
    """
    A person completes GCP training. Valid for gcp_validity_months unless the certificate prints an expiry.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    person: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['DutiesStarted',
                       'DutiesEnded',
                       'TrainingCompleted',
                       'GcpCompleted']} })
    expires_on: Optional[date] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GcpCompleted']} })
    occurred_on: date = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })


class IrbApprovedVersion(Event):
    """
    The IRB approves a protocol version. Training on that version cannot be dated earlier.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://oracle.example/ontology'})

    protocol_version: ProtocolVersion = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['TrainingRecord', 'TrainingCompleted', 'IrbApprovedVersion']} })
    occurred_on: date = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Address.model_rebuild()
NamedSite.model_rebuild()
Person.model_rebuild()
RoleSlot.model_rebuild()
Study.model_rebuild()
ProtocolVersion.model_rebuild()
Task.model_rebuild()
DelegationEntry.model_rebuild()
DelegationLog.model_rebuild()
TrainingRecord.model_rebuild()
TrainingLog.model_rebuild()
Event.model_rebuild()
DelegationAuthorized.model_rebuild()
DutiesStarted.model_rebuild()
DutiesEnded.model_rebuild()
TrainingCompleted.model_rebuild()
GcpCompleted.model_rebuild()
IrbApprovedVersion.model_rebuild()
