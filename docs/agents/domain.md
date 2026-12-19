# Domain docs

## Before exploring code
Read root `GLOSSARY.md` when it exists, along with the relevant decisions in `docs/adr/`. Also read [docs/THREAT_MODEL.md](../THREAT_MODEL.md) and any approved project overrides linked from `AGENTS.md`. If a document is absent, continue without calling it out unless it was previously established and its absence leaves an authority or threat-model decision unresolved. The `domain-modeling` skill adds documents when this work settles a term or decision.
## Layout
The repository has one domain context. Keep glossary terms in root `GLOSSARY.md`, architecture decisions under `docs/adr/`, the universal threat model in `docs/THREAT_MODEL.md`, and approved project amendments in `docs/THREAT_MODEL_OVERRIDES.md` when that file is established.
## Use glossary terms
Use glossary terms in issue titles, refactor proposals, hypotheses, and test names. Distinguish Owner, Orchestrator, Planner, Implementor, and Independent Reviewer. Use standing mandate, acceptance, hold, revocation, inventory contract, compatibility reference, and adoption only with their recorded meanings. If a needed term is missing, note the gap for `domain-modeling`.
## Flag conflicts with decisions
If proposed work conflicts with an ADR or a current decision, name the record and explain why it may need revisiting. Distinguish current rules from historical entries that a later amendment explicitly superseded. Do not treat a historical decision as active merely because its text remains in the repository, and do not erase that text when recording supersession. Resolve authority and threat-model conflicts for the affected work rather than silently choosing the more convenient rule.
