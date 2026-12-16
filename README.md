# FilmCraft Tracker

[Open the tracker](https://dodgydave67.github.io/filmcraft-tracker/) · [Sync history and manual runs](https://github.com/dodgydave67/filmcraft-tracker/actions/workflows/sync.yml) · [Upstream audit](https://github.com/storytold/filmcraft/issues/6567)

This independent dashboard reads the 104 named tasks on 14 public FilmCraft issues. The CSV and table preserve the planning baseline. The [published snapshot](https://dodgydave67.github.io/filmcraft-tracker/progress.json) supplies live checkbox progress, issue states and PR activity.

## Using the tracker

- Tick or untick a named check in its upstream tracker to change completion. This dashboard has no write access to those issues.
- Changes normally appear after the next successful GitHub Actions run. The schedule requests a run every ten minutes. GitHub can delay schedules. A visible page checks the published snapshot every 30 seconds. The reload button retrieves the latest publication.
- A check with an open, directly identified PR shows In review. Draft PRs or explicit in-progress markers show In progress. Merged PRs await verification. Only a tick completes a check. A checked box records progress and is not independent proof of a passing build.
- Associate a FilmCraft PR with a check by including its full GitHub pull URL or “PR #123” on that checklist line. A PR cross-referenced or connected to the parent issue can also identify the check by its ID in the PR title. This lookup covers the last 50 cross-reference and connection events per issue. Related PRs in the baseline CSV provide context.
- The seven-day filter uses the most recent update to a parent issue or associated PR, including comments and edits unrelated to an individual check.

## Handling changes

The synchroniser matches stable D and F IDs across all registered issues. Reordering tasks, changing issue titles and moving a unique ID between known issues require no manual remapping. Moved IDs, changed source links and edits that remove the original scenario or check text are flagged for review. The baseline stays unchanged.

If a task disappears, is duplicated, appears under a new ID, or a required API read fails, the build stops before publishing. The last valid release stays online. If its timestamp is more than 30 minutes old, the dashboard displays a warning. Open the sync history and inspect the failed step. Check whether the source was moved, split or reformatted before changing the mapping. Avoid inferring completion from issue closure.

For a newly agreed scope, align the CSV, HTML rows, set totals and expected ID list in sync.py. Run the tests and compare progress with the original issues before publishing. If scheduled runs were paused after extended repository inactivity, re-enable the workflow in Actions. A maintainer can also select Run workflow to resync on demand.

## Development

Use Python 3.11 or later and an authenticated GitHub CLI with read access to the public source repositories. Run the following from the repository root.

~~~sh
python -m unittest -v
python sync.py
python -m http.server 8000 --bind 127.0.0.1
~~~

The workflow uses GitHub's built-in token and standard Linux runners. Only the selected public assets reach Pages. Publication verifies the live snapshot against the build hash. No personal tokens are required on the site.

