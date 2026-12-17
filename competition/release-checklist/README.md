# Review before public release or submission

Each gate needs its own dated evidence. The [owner's field and device checklist](../../artifacts/rc-5-9/OWNER_RU.md) covers equipment, physical collection and mobile trials.

## Laboratory and software

- [x] Isolated browser candidate and API deployed. The browser uploaded a generated portrait clip, moved the graph cursor, and exported a matching report. [Evidence](../../artifacts/rc-5-9/mobile-release.json)
- [x] Optional measurement validation, experimental tracker, corrected clock mapping, saved configuration and reset exercised. [Test](../../frontend/e2e/calibration.test.mjs)
- [x] [Synthetic manifest replay](../../artifacts/field-workflow/README.md) and offline browser run completed on the development machine.
- [ ] Check the actual stage SHA and model digests before each new review. Test current availability after idle. Retain the [known limits](../../artifacts/rc-5-9/HOSTING.md) in presentation materials.
- [ ] Complete the equipment measurements and physical acceptance before rig operation. Preserve attempts, exclusions, analysis windows and references. Reproduce results with another operator before claiming independent evidence.
- [ ] Test on actual Android Chrome and iPhone Safari with permission. Verify the event computer and projector offline with a second operator. Record any failure and recovery.
- [ ] Before wider access, review rate limiting, media isolation, incident logging, CPU limits, deployment rollback and current build history. Obtain separate owner approval before production replacement.

## Student and supervisor sign-off

- [ ] Recheck the [organizer's 2027 rules](../../docs/COMPETITION_REQUIREMENTS.md), current application fields, deadline, eligibility, attendance, equipment restrictions and any costs. Confirm the team's category privately.
- [ ] Each contributor records original work and assistance. Students can point to the code, derive the inference assumptions, run the tests and explain an abstention and a failure. Review the [authorship record](../authorship/README.md) with the supervisor.
- [ ] Verify permissions for every public screenshot, recording, dataset excerpt and software license. Keep names of minors, private footage, original registration documents and credentials out of the repository.
- [ ] Reconcile abstract, manuscript, visual description, slides, claims and figure hashes with the chosen commit. Confirm English A4 length, required sections and screenshot references. Inspect PDFs and test links in an anonymous session.
- [ ] Record and check the English walkthrough in at most two minutes. Obtain permission to publish it. Confirm the public or unlisted link works without sign-in. Practice the live demo and questions.
- [ ] The supervisor and owner review final disclosures, applicable terms, fees and rights. Only an authorized person may file the application. Save the submission receipt privately.
