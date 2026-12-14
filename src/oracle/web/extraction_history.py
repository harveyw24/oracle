"""What each extraction version changed, from docs/project (decisions.tsv, results.md) and the variant definitions in
oracle.extract. Extraction versions are their own namespace, shown as E1..E5.4, apart from agent versions v1..v7."""

HISTORY = [
    {
        "id": "v1",
        "title": "Baseline: one description per type, no normalizers",
        "changes": [
            "Classifies each document from its first 3,000 characters against a one-line description per type.",
            "Extracts the chosen type's fields, with the Pydantic fact model as the JSON schema.",
            "Values stay as the model returned them.",
        ],
        "evidence": [],
    },
    {
        "id": "v2",
        "title": "Sharper document types and a signature rule",
        "changes": [
            "Descriptions for unblinding procedure, delegation log, training log, calibration certificate, budget,"
            " agreement and lab certificate say what each is not.",
            "A signature field counts a printed or italic name with a date as signed; a blank line is not.",
            "Normalizers mark such a signature signed and treat a delegation log with no entries as no log.",
        ],
        "evidence": [
            "Motivated by dev failures that were extraction noise: a clinical trial agreement read as executed,"
            " an unblinding procedure filed as IP handling, a deviation log read as a delegation log.",
        ],
    },
    {
        "id": "v3",
        "title": "Reads scanned pages through local OCR",
        "changes": [
            "Image-only PDFs get a hidden text layer from local OCR (rapidocr, 330 dpi) before any reader sees them.",
            "Temperature and usage logs are described as other, not as calibration certificates.",
        ],
        "evidence": [
            "OCR matches 97.5% of words and 97.3% of numeric tokens on 90 dev scans.",
            "Without it, agent v5 raised 23 false positives on six dev binders (a certificate on file looked missing).",
            "Cold price on binders m01-m06: $0.092 and 64 s per binder.",
        ],
    },
    {
        "id": "v4",
        "title": "Rejoins wrapped dates, classifies in two steps",
        "changes": [
            "A date whose year wraps onto the next line of a narrow table column is rejoined before extraction.",
            "Classification asks the v3 question, then a narrow second question only for other, sponsor requirements,"
            " IP handling and shipment records, so every v3 classification stands.",
            "Two new document types: the sponsor's delegation task matrix and the IP accountability ledger.",
            "A schema note names the delegation log's Start column.",
        ],
        "evidence": [
            "Before, every start date of one delegation log read null because the PDF text ends '30-Nov-202' then '6'.",
            "Cold price on binders m01-m06: $0.146 and 70 s per binder, $0.054 more than v3.",
        ],
    },
    {
        "id": "v5",
        "title": "Fields by meaning, core fields flagged, generic records",
        "changes": [
            "New system prompt: a wrong value is worse than null, find a field by meaning across institutions'"
            " formats, choose among several dates, read tables, never infer.",
            "The document prompt names the type and what it is; classification judges what a document is, not what"
            " it is about.",
            "Fields the checks read are marked 'Needed by the checks'; one extracted as null is flagged to the agent.",
            "A document typed other is read into a generic record (title, issuer, dates, people, requirements).",
            "Optional extractor notes where a value could not be read cleanly. Runs at low effort.",
        ],
        "evidence": [
            "Notes sit on a field that was wrong or missing only 4-9% of the time, so v5.1 turns them off.",
        ],
    },
    {
        "id": "v5.1",
        "title": "Batched classification, notes off",
        "changes": [
            "Classification goes 40 documents to a call (path and first 1,500 characters each), with a"
            " per-document fallback for any path the answer omits.",
            "Extractor notes off; a shorter system prompt.",
        ],
        "evidence": [
            "Not run itself. Its nearest saved arm, v5 with batching and notes still on, cut calls 43% (557 against"
            " 983) and cost $0.32 against $0.71 on the same three binders.",
        ],
    },
    {
        "id": "v5.2",
        "title": "Deviation and IRB logs, the sponsor's reporting window",
        "changes": [
            "Two document types: protocol deviation log and IRB correspondence log.",
            "Sponsor requirements gain the window for reporting deviations to the IRB (days, working or calendar,"
            " category, counted from awareness or occurrence).",
            "A document typed other is reread as sponsor requirements when it states such a window.",
        ],
        "evidence": [
            "Late IRB deviation reports were the largest miss class on dev: 18 expected findings, best arm found 4.",
        ],
    },
    {
        "id": "v5.3",
        "title": "Task credentials and activity logs",
        "changes": [
            "Two document types: a task credential (person, scope, issuer, issued, expires) and an activity log"
            " (task and dated entries with who did each).",
            "Sponsor requirements gain credential rules: the credential a task needs and the months until reissue.",
        ],
        "evidence": [],
    },
    {
        "id": "v5.4",
        "title": "Consent components and language",
        "changes": [
            "A consent form records its component (main, assent, parental permission, translation, short form)"
            " and language.",
            "Components inherit the parent consent's version and are not judged as standalone consents.",
        ],
        "evidence": [],
    },
]
