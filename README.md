# An Analysis of Flaky Tests in Popular Go Projects

This bundle holds scripts, data, and presentations for the work
“An Analysis of Flaky Tests in Popular Open-Source Go Projects”.
Commands below are run from this directory.

## Building the Database

Run `python initial_search.py` to generate `pre-candidates.csv` beside the script. This performs live GitHub searches and overwrites the output file. Authentication can be supplied through `GITHUB_TOKEN` or `GH_TOKEN`. 

In the full database workflow, load `pre-candidates.csv` as table `a` in the query tool and run:

```sql
SELECT a.URL + " ", a.repository, a.title, a['closed at'] ORDER BY a.repository, a['closed at'] DESC
```

Rename the first output column to `URL` and save as
`no-description-pre-candidates.csv`. Entries found during manual inspection to have closed unsuccessfully are removed from this review version.

Both tables record the GitHub URL, repository, title, and closure timestamp in ISO 8601 format. The URL identifies the GitHub entry; the query's trailing space is formatting. `pre-candidates.csv` also carries the entry's GitHub description.

`candidates.csv` begins with repository and title, followed by separate pull-request/commit and issue URLs, then the closure timestamp. Manual review separates URLs, combines overlapping entries, and orders records by repository.

`categorization.csv` records the reviewed test groups and their categorizations.

## Database Processing

Findings are summarized in `data/categorization.csv`. `data/occurrence_by_root_cause.csv` contains 27 target/event estimates across the 22 groups listed in `reproduction/verified_tests.txt`. Some groups contribute more than one estimate due to different estimatable criteria.

The following commands can help generate the figures:
```bash
python figure_scripts/fix_lines_by_root.py
python figure_scripts/line_count_vs_fix_size.py
python figure_scripts/blame_time_cdf.py
python figure_scripts/occurrence_by_root_cause.py
```

## Reproduction

Scripts in `reproduction/` share `_runner.py`. Example usage:

```bash
python reproduction/caddy/TestGetEmail/run.py --runs 500 --seconds 3600
```

Exit codes: 0 passed, 1 subject failure, 2 setup error, and 124 timeout.

Runners require Python 3.10+, Docker/BuildKit, and the case-specific native Git, Go, upstream build tools, and platform specified in their script.

`python reproduction/verify.py` previews the queue in `reproduction/verified_tests.txt` without executing subjects. After separate execution authorization, add `--execute --output NEW_DIRECTORY` to collect each group sequentially for 30 minutes after setup.
