# Delegated tasks: who may do them, and sponsor-required task credentials

Verified 2026-12-13 against the sources below. Motivated by the dev failure on dataset v4.1 (binders p02 p05 p08 p11
p14 p17): (A) staff delegated a task whose sponsor-required credential is lapsed or missing, and (B) log entries made
by people not delegated the task.

## What the sources say

### ICH E6(R3) (final, 16 Jun 2026)

https://database.ich.org/sites/default/files/ICH%20E6(R3)_Step4_FinalConsolidatedGuideline_2026_0616_.pdf, text read
from the PDF.

- Principles 5 and 5.1: "Clinical trials should be designed and conducted by qualified individuals." ... "Individuals
  involved in a trial should be qualified by education, training and experience to perform their respective task(s)."
- 2.3.1: "The investigator may delegate trial-related activities to other persons or parties." The investigator "retains
  the ultimate responsibility and should maintain appropriate oversight of the persons or parties undertaking the
  activities delegated".
- 2.3.2: "The investigator should ensure that persons or parties to whom the investigator has delegated trial-related
  activities are appropriately qualified and are adequately informed about relevant aspects of the protocol, the
  investigational product(s) and their assigned trial activities". Training "should correspond to what is necessary to
  enable them to fulfil their delegated trial activities that go beyond their usual training and experience."
- 2.3.3: "The investigator should ensure a record is maintained of the persons and parties to whom the investigator has
  delegated trial-related activities."
- 2.10.1: "Responsibility for investigational product(s) management, including accountability, handling, dispensing,
  administration and return, rests with the investigator/institution." 2.10.2: when delegated to a pharmacist or
  another individual, "the delegated individual should be under the oversight of the investigator/institution."
- 12.2 (source records): "Source records should be attributable, legible, contemporaneous, original, accurate and
  complete." An entry is attributable to a person; whether that person held the task is read from the delegation
  record (2.3.3).
- Appendix C, Essential Records Table: "Documentation of delegation of trial-related activities by the investigator".

### FDA Guidance for Industry, Investigator Responsibilities: Protecting the Rights, Safety, and Welfare of Study
### Subjects (Oct 2009)

https://www.fda.gov/media/77765/download, section III.A, text read from the PDF.

- III.A.1 (appropriate delegation): "The investigator should ensure that any individual to whom a task is delegated is
  qualified by education, training, and experience (and state licensure where relevant) to perform the delegated
  task." "In some cases a protocol may specify the qualifications of the individuals who are to perform certain
  protocol-required tasks ..., in which case the protocol must be followed". The list of delegates "should also
  describe the delegated tasks, identify the training that individuals have received that qualifies them to perform
  delegated tasks ..., and identify the dates of involvement in the study."
- III.A.2 (adequate training): "If the sponsor provides training for investigators in the conduct of the study, the
  investigator should ensure that staff receive the sponsor's training, or any information ... pertinent to the staff's
  role in the study." Staff should be "competent to perform or have been trained to perform the tasks they are
  delegated".

### 21 CFR (drugs)

- 312.53(a), https://www.law.cornell.edu/cfr/text/21/312.53: the sponsor selects investigators "qualified by training and
  experience as appropriate experts to investigate the drug". 312.53(c)(2) asks for a CV "showing the education,
  training, and experience that qualifies the investigator". There is no (a)(1).
- 312.60, https://www.law.cornell.edu/cfr/text/21/312.60: the investigator is responsible "for ensuring that an
  investigation is conducted according to the signed investigator statement, the investigational plan, and applicable
  regulations ... and for the control of drugs under investigation."
- 312.61, https://www.law.cornell.edu/cfr/text/21/312.61: "An investigator shall administer the drug only to subjects
  under the investigator's personal supervision or under the supervision of a subinvestigator responsible to the
  investigator. The investigator shall not supply the investigational drug to any person not authorized under this part
  to receive it."

## What they do not say

None of these sets a reissue period for a task credential or names which task a given credential covers. No source
says that a log entry by a person outside the delegation record is itself a violation; the sources require that the
investigator delegate only to qualified, trained people, keep the record of delegation, and control the drug. The
credential period, the credential kind and the task it covers come from the sponsor's own plan (the FDA guidance
expects staff to receive the sponsor's training and a protocol may set qualifications). The auditor therefore uses no
default period: check A runs only when a sponsor document in the binder states a credential and its reissue period.
Check B runs only when the delegation record and the task legend (the log's own or the sponsor matrix) tie the log's
activity to a task code.

## Consequences for the auditor

- A (training.task_credential_lapsed, P1): the sponsor states "credential X is reissued every N months" and the task
  it is required for; a person delegated that task needs a current X at activation (issued within N months, or
  unexpired when it prints an expiry). A missing credential is the same finding: it is not evidence of training for the
  delegated task (FDA guidance III.A.2; E6(R3) 2.3.2). Tier P1: the sponsor sets it as a condition for the task and a
  monitor will not accept the delegation, but it does not stop the site from starting.
- B (delegation.log_entry_not_delegated, P1): an activity-log entry for a task by someone not delegated that task on
  the entry's date (E6(R3) 2.3.3, 2.10.1; 21 CFR 312.61). Investigational product handling by an undelegated person
  also bears on 312.61's rule that the drug is supplied only to authorized persons.
- Initials that match nobody on the known staff, or more than one person, are not judged: the entry is not
  attributable to one person (E6(R3) 12.2), so the auditor cannot say who made it.
- No "expiring soon" variant: the sponsor's reissue period is a hard window, and no source defines a warning period.
