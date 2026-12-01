# TalentSync Documentation

Use this index to find the right level of detail. The root [README](../README.md) is the product overview; the documents below preserve setup instructions, implementation notes, evaluation history, and operational guidance.

## Start here

| Goal | Document |
|---|---|
| Understand the product, architecture, and quick start | [Root README](../README.md) |
| Configure backend or frontend environment variables | [Configuration reference](CONFIGURATION.md) |
| Set up a Windows development environment | [Local setup](LOCAL_SETUP.md) |
| Follow complete manual candidate/recruiter workflows | [Workflow testing handbook](WORKFLOW_TESTING_HANDBOOK.md) |

## Build and operate

| Topic | Document |
|---|---|
| HTTP routes, request contracts, and error codes | [API reference](API.md) |
| Models, ownership, retention, and Alembic history | [Database](DATABASE.md) |
| Backend and frontend checks | [Testing](TESTING.md) |
| Backups, restore, retention, and storage maintenance | [Operations](OPERATIONS.md) |
| Security controls and privacy boundaries | [Security and privacy](SECURITY_PRIVACY.md) |
| Threats, mitigations, and open risks | [Threat model](THREAT_MODEL.md) |
| Production configuration guidance (not a verified deployment) | [Deployment](DEPLOYMENT.md) |

## Technical and educational references

| Topic | Document |
|---|---|
| PDF parser strategy and extraction metadata | [PDF parser guide](../pdf_parser/README.md) |
| Text normalization and skill extraction | [Preprocessing guide](../preprocessing/README.md) |
| FAISS retrieval and TF-IDF fallback | [Retrieval guide](../retrieval/README.md) |
| Labelled skill extraction evaluation | [Evaluation notes](SKILL_EXTRACTION_EVALUATION.md) |
| Backend service and API notes | [Backend guide](../backend/README.md) |
| Frontend commands and app structure | [Frontend guide](../frontend/README.md) |
| Project notebook context | `notebooks/` |

## History and status records

These files are dated records of earlier audits, implementation phases, or planning. Their findings describe the revision and environment named in each document; use the current root README and current setup/API references for present behavior.

| Record | Purpose |
|---|---|
| [Engineering log](ENGINEERING_LOG.md) | Investigation, implementation, and verification entries over time |
| [Final report snapshot](FINAL_REPORT.md) | Release-candidate status snapshot from its dated verification |
| [Baseline audit](BASELINE_AUDIT.md) | Initial baseline and investigation record |
| [Repository audit](AUDIT.md) | Historical audit and discrepancies |
| [Changelog](../CHANGELOG.md) | Phase-oriented change history |
| [Roadmap notes](../roadmap.md) | Planning checklist; not a promise or current feature list |
