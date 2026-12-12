# Graph representation experiment

The experiment projects the same typed truth documents into normalized records, then evaluates one shared Python requirement specification with a NetworkX property graph and RDF/SHACL. The shared projection resolves identities, selected records and version normalization. Both engines therefore inherit errors in that projection and specification. This compares execution and provenance mechanisms, while leaving independent policy authoring for future work.

Reproduce against the frozen development snapshot used for the initial run. Install the prototype-only dependencies in an isolated environment and run from the repository root.

```sh
mkdir -p /tmp/oracle-graph-bakeoff-ae2f0af
git archive ae2f0aff7149d0bb856b7790267bcab5df9c1a4c data/dev | tar -x -C /tmp/oracle-graph-bakeoff-ae2f0af
uv run --with networkx==3.7 --with rdflib==7.6.0 --with pyshacl==0.31.0 python -m prototypes.graph_bakeoff.run /tmp/oracle-graph-bakeoff-ae2f0af/data/dev --output /tmp/oracle-bakeoff.json
```

The report contains expected check and subject pairs, findings, source document paths, differences, the inventory extension and temporal assertions. Compare its results with the answer keys and inspect the evidence. A zero difference alone does not validate the source paths or cases absent from this cohort.

On the initial snapshot, both engines matched all 26 in-scope expected check and subject pairs over 12 binders. The temporal example returned both conflicting claims on the shared inclusive boundary and one claim on either side. The added inventory requirement returned the expected dev-10 asset mismatch. Each engine produced the document paths for the dev-04 unsigned 1572 and expired lab certificate. The benchmark contains only the synthetic v1 cases and does not establish clinical correctness.

The shared specification means the inventory requirement is authored once for both backends. The property engine executes graph traversal in Python. The RDF engine compiles the same clauses to SHACL-SPARQL and consumes validation results. This arrangement does not measure the complexity of independently authored SHACL shapes. Choosing a production representation still requires review of independent requirement authoring, explanation quality and the corrected development dataset.
