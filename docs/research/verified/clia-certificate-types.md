# CLIA certificate types

Source read on 2026-12-12: CMS, "How to Obtain a CLIA Certificate"
(https://www.cms.gov/regulations-and-guidance/legislation/clia/downloads/howobtaincliacertificate.pdf).

- "Certificate of Waiver (CoW): Issued to a laboratory that performs only waived tests."
- "Certificate of Compliance (CoC): Issued to a laboratory that performs nonwaived moderate and high complexity testing" after a survey.
- "Certificate of Accreditation (CoA): Issued to a laboratory that performs nonwaived moderate and high complexity testing" based on a CMS-approved accreditation organization.
- "All certificate types allow waived testing to be performed; however, the certificate a laboratory obtains must be for the most complex category of testing the laboratory performs." All types are effective for two years.

Used by `lab.certificate_type_insufficient`. CDC "Waived tests" (cdc.gov/labquality/waived-tests.html) defines waived tests as simple, low-risk tests. It does not list which analytes are waived. `src/oracle/clia.py` therefore holds a small model table of analyzer tests treated as nonwaived; it is a simplification, not a CLIA categorisation.
