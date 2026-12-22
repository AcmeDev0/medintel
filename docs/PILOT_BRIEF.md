# MedIntel pilot 01 | Reviewer brief

**Question for the panel**\
A Nigerian team proposes software that prioritises chest images for a clinician to review. Which sources can support an evidence plan, which claims would overreach, and what still needs clarification before a hospital study?

This exercise uses documents and a fictional scenario only. No patient records, clinical deployment, product endorsement or clearance decision are involved. The [17-source register](PILOT_SOURCES.md) covers 648 PDF pages. Start at the suggested pages and expand the review as needed. A page spot check alone cannot justify whole-document verification.

## Assemble the panel

| Specialty in the queue | Experience to look for | Lead records | First task |
|---|---|---|---|
| Regulatory | Nigerian medical device regulatory affairs specialist who has prepared a NAFDAC dossier, ideally for standalone software | 01–04, 07–08, 11 | Resolve the scope of the dedicated software guide and compare gazetted and draft texts. |
| Privacy | Nigerian privacy lawyer or data protection officer with hospital research and external processing experience | 05–06 | Identify questions about sensitive data, purpose, processing basis, transfers and provider terms. |
| Software | Biomedical or medical software quality engineer with risk management, verification and change control experience | 09–10, 13–14 | Distinguish software product controls from controls on manufacturing tools. |
| Clinical | Radiologist or clinical investigator familiar with diagnostic accuracy and workflow evaluation | 12, 16–17 | Review the triage claim, reference standard, uncertainty and risks to clinical workflow. Involve a biostatistician for record 16 if needed. |
| Security | Medical device or hospital security specialist familiar with product security documentation | 15 | Check the scope of security evidence and its relevance to the proposed deployment. |

One person can cover multiple specialties if qualified. Keep the second reader independent of the lead. Add a Nigerian research ethics specialist before extending the scope to human participants or patient data. The [NHREC code](https://www.nhrec.net/nhrec/National_Code_for_Health_Research_Ethics_v7.0.pdf) is a candidate for later version checking. It is outside this batch.

## Run the pilot

1. Ask each candidate for a relevant example of work, current affiliation, available time, fee expectations and conflicts. Agree confidentiality, attribution, compensation and any employer permission in writing. Confirm qualifications before provisioning an expert key. A reviewer contributes in a personal capacity unless formally authorised otherwise.
2. Hold a 30-minute kickoff with the regulatory and software leads. Use 01 and 03 to compare a dedicated guide with a draft. Add the privacy lead for 05. Ask each person to send one independent assessment before expanding assignments.
3. Review 01–06 first, then 07–12, then 13–17. Allow reviewers to estimate the full workload after the first three. Send publisher links and the recording template below. Avoid circulating local PDFs without permission.
4. Have the second reader record their view privately before seeing the lead's decision. The app has a shared history and a single current decision per source. It does not enforce two signatures or restrict experts to their assigned records. For independent reads, collect notes separately and use one designated expert to record the reconciled outcome. If the reviewers disagree, choose pending and ask a third specialist to adjudicate.
5. In **Workbench → Expert source validation → Load or refresh review queue**, choose **Pilot 01** and search by specialty or title. Inspect the original and registered pages. Record each decision sequentially. Refresh after a conflict and recheck the source before resubmitting. Preserve notes privately before refreshing. See the [workflow guide](CORPUS_REVIEW_GUIDE.md).
6. Record 03 and 12 as pending or rejected with reasons. [NAFDAC lists the 2026 text as a draft](https://nafdac.gov.ng/draft-regulations/). [The follow-up document](https://nafdac.gov.ng/wp-content/uploads/Files/Resources/Guidelines/Pharmacovigilance/2026/NAFDAC-Guidelines-for-Post-Market-Performance-Follow-up-PMPF-for-Medical-Devices-including-IVDs.pdf#page=5) prints conflicting date order. Request a corrected edition or authoritative clarification. Register a replacement as a fresh candidate. Do not infer legal force from the year in a filename.
7. Close the batch when every record has a documented disposition, including explicit unresolved issues and a responsible follow-up person. Report counts separately for verified, rejected, pending with reasons and untouched. Track actual minutes, disagreements and missing sources. Avoid approval quotas. Rebuild the index only after clearance for provider processing and review of the full eligible set. Use the same SQLite database as the workbench.

## Independent review note

Copy once per record. Keep completed notes outside Git.

- Record number, title, file hash and publisher URL
- Reviewer, specialty, date, conflicts and time spent
- Document type, jurisdiction, current status and effective-date evidence
- Supporting PDF page, clause and the specific claim it supports
- A claim it cannot support, applicability limits and any conflicting source
- Reuse basis for local storage, embeddings and external model processing
- Proposed decision and reasoning, including unresolved questions
- Second reader, disagreement, resolution and next owner

## Invitation

**Subject — Independent review of Nigerian health software evidence sources**

Dear [Name],

I’m developing MedIntel, a research workspace that helps health teams trace claims to original documents. I’m inviting you to review [record numbers] because of your experience in [specialty].

Our example is a fictional chest-image triage tool. Could you join a 30-minute introduction and independently assess one source before we agree on the remaining scope? I’d like your view on its current status, the exact pages we can rely on, and where a team could misinterpret it. A finding that we should withhold a source is useful.

Please let me know your availability, fees, potential conflicts and any institutional permission needed. We will agree on attribution before naming participants. This invitation carries no request for institutional endorsement.

Thank you,\
[Name] · MedIntel
