# Natural-source acquisition — candidate catalog

2026-12-02. Candidate sources researched; no ingestion, license clearance, annotation or model execution claimed. Keep V1 and synthetic seed unchanged.

| Domain | Candidate source | Material |
|---|---|---|
| Community Campaign | https://catalog.data.gov/dataset/parks-special-events ; https://www.gov.uk/government/publications/your-guide-to-organising-a-street-party/your-guide-to-organising-a-street-party | public event records and organizing guidance |
| Payment Request | https://www.acquisition.gov/far/subpart-32.9 ; https://data.open-contracting.org/en/ | payment rules and procurement records; check actual payment field coverage |
| Recycling Inventory | https://www.data.gov.uk/dataset/f4242037-4775-4856-89d7-bedc32e76443/materials-facilities-waste-and-sampling-data-january-to-december-2025 ; https://www.gov.uk/government/publications/materials-facilities-waste-sampling-and-reporting | operator-reported material flows and sampling rules |
| Resource Booking | https://library.indianapolis.iu.edu/policies/group-study ; https://library.uconn.edu/services/student-study-spaces-meeting-rooms/group-studies/ ; https://www.library.vanderbilt.edu/policies/study-room-policies/ | real reservation policies; no transaction dataset verified |
| Insurance Claims | https://agents.floodsmart.gov/manuals | claims procedures and historical editions |
| Access Management | https://csrc.nist.gov/Projects/risk-management/about-rmf/assess-step/assessment-cases-download-page | access-control assessment cases |
| Manufacturing | https://huggingface.co/datasets/muruganmath/Manufacturing-Industry-Datasets | aggregated industry documents; upstream rights need review |
| Clinical Referral | https://sd-asc-uat5-ui-sd.metadata.works/browser/dataset/286838 ; https://sd-asc-ui-sd.metadata.works/browser/dataset/286829 | public referral specifications, rules and administrative examples; no patient-level records |
| Cross-domain | https://pdi.fbk.eu/pet-dataset/ ; https://huggingface.co/datasets/patriziobellan/PET | annotated process descriptions and methodology; label mapping required |

## Acquisition rules

Distinguish synthetic (authored), natural (unaltered source passages or records), natural-derived (transformed/serialized or contrastive examples based on documented sources). Preserve original text and context for exact evidence; do not treat transaction observations as normative rules. Keep source URL, publisher, edition, retrieval date, content hash, section/record locator, license and privacy review, transformation history, family and split. Public availability is not permission to redistribute or train. Prefer openly licensed or public-domain materials, exclude personal and confidential data, and verify third-party rights. No patient-level data or customer material without explicit authorized governance. Keep whole document families, organizations where feasible, and derivatives together across splits; reserve independent sources before intervention selection. Check benchmark contamination and duplicates. Annotate independently and retain uncertainty. Start with 10 source families per domain as a proposed pilot, not a committed count; expand only after quality review. Do not count multiple passages or renderings as independent families.
