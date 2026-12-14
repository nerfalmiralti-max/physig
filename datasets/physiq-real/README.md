# PHYSIQ real recordings

**No real recordings are included.** This is the entry point to the private dataset. A plan is not a result. Read [the field study](../../docs/FIELD_STUDY.md) before assigning whole sessions to groups.

From the repository root, run `.\.venv\Scripts\python.exe -m experiments.field_study init` once. The default root is `datasets/physiq-real/private/`. Every child of this directory's parent except this README is ignored by Git. For an unsynced external location pass `--root D:\private\physiq` **before** each subcommand. Exclusion from Git is not access control. Protect files with the school's approved storage policy.

| Private location | Contents |
| --- | --- |
| plan.csv | 72 proposed releases, all initially planned. Keep failure, exclusion and non-attempt reasons here. |
| pilot, development | Engineering and tuning material, never locked assessment. |
| locked-evaluation | Fresh supported baseline releases, frozen before scores are opened. |
| unsupported-motion | Dedicated condition violations and visibility challenges. |
| release-comparison | Separate matched manual and automated trials after hardware acceptance. |
| originals | Anonymous sensor originals for derived windows. |
| metadata | One JSON form per independent release, generated with `new`. |
| packets | Raw PNG frames, decoder timestamps and fingerprints. |
| annotations | Separate anonymous observer CSVs and private progress drafts. |
| manifests | Versioned configuration and data fingerprints. Save an independent digest externally. |
| results | Trial metrics, numerical series, comparison table, vector chart and file hashes. |
| synthetic | Only for a separate rehearsal root. Never count as physical work. |

Keep the default root private. Never use a force-add on it. Stories, device owner names, contact information, screenshots containing identities and consent forms belong outside the research files.
