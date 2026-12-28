# MedIntel · Closed external evaluation

This is the Phase 10E entry point for five Nigeria neonatal phototherapy papers. Only the review portal is online. No local server, project login, model, Google key, original database or private registry is exposed. The separate free MedIntel database in Ireland stores pseudonymous decisions and reviewer criteria. These are separate from localhost. The remote assignment combines one country decision and one claim per paper. Do not count both as independent reviews of a paper.

## Distribute privately

The common address is https://medintel-review.vercel.app/. Send each reviewer only their own invitation text file from the Windows-user-restricted data/reviewer-invitations folder. Local file links will not open on someone else's machine. Attach the file or copy its contents into a private message. Do not forward the whole folder or send a shared credential.

Suggested invitation

> I invite you to independently evaluate five published papers for the MedIntel neonatal phototherapy pilot in Nigeria. Please use your personal code at https://medintel-review.vercel.app/. Record your criteria before opening the papers. Check the original study locations, the role of phototherapy and the support for each draft claim. Submit one assessment per paper. Please avoid patient identifiers or personal details. Your coordinator will see progress and final decisions. Contact me privately if you have a conflict of interest, cannot access a source or wish to withdraw before submitting.

## Monitor and conclude

Use Coordinator.txt at the same URL. A and B assess each paper independently. Refresh to see submissions. Both must complete a paper before the coordinator sees its decisions. C adjudicates disagreements and uncertain pairs. Only two first-round decisions count towards raw agreement. A third uncertain decision is unresolved. Do not force agreement or claim validation based on submissions alone.

Reserve codes are disabled. A replacement retires the previous code immediately. Completed judgments stay locked and the substitute completes outstanding work only. This change is permanent. Document the change in the study log.

Download results after each round. The JSON includes reasons and quotations. Keep exports private and store them with the local study records. The coordinator view uses the hosted database, with no automatic write-back to localhost. Access codes expire on 25 February 2027 at 19:07 UTC. Expiry does not delete data. Close access and apply the agreed retention schedule after the study. Check the project before invitations after extended inactivity.

## Operational notes

The public static deployment is separate from the main Vercel project. Only the HTML, CSS, client JavaScript and deployment headers are published. The client template uses the project's Supabase URL and publishable key. Never substitute a service-role credential. The private schema is created by setup.sql. The packet exporter reads the frozen local evaluation and verifies the five claim anchors. It does not create accounts or upload data. No hosting or credential changes occur from running the exporter alone. No paid Render resources are required.
