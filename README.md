# arxiv-dates

Tiny CLI that emits JSON for arXiv submission history, Atom metadata, and an estimated announcement time.

## Why arxiv-dates?

- The /abs page hides per-version timestamps in HTML.
- The Atom API exposes first-submission and last-updated timestamps.
- Announcement times are not exposed directly, so this tool estimates them from the public schedule.

## Installation

Requires Python 3.10+ and `uv`.

```bash
uv pip install -e .
```

## Usage

```bash
arxiv-dates https://arxiv.org/abs/2410.21169
arxiv-dates 2410.21169v4
```

JSON output (always):

```json
{
  "id": "2410.21169",
  "requested_version": "v4",
  "abs": {
    "submitted_on_date": "2024-10-28",
    "submitted_version": "v1",
    "last_revised_date": "2025-04-16",
    "this_version": "v4"
  },
  "submission_history": [
    {
      "version": "v1",
      "submitted_utc": "2024-10-28T16:11:35Z",
      "announcement_utc_est": "2024-10-29T00:00:00Z",
      "size": "1,804 KB"
    }
  ],
  "atom": {
    "published": "2024-10-28T16:11:35Z",
    "updated": "2025-04-16T12:34:56Z"
  }
}
```

## Run without install (uvx)

```bash
uvx --from git+https://github.com/mrshu/arxiv-dates arxiv-dates https://arxiv.org/abs/2410.21169
uvx --from git+https://github.com/mrshu/arxiv-dates@v0.1.0 arxiv-dates 2410.21169v4
```

## For AI agents

- Output is stable JSON on stdout.
- Designed to be pipe-friendly: `arxiv-dates <id> | jq ...`
- `announcement_utc_est` provides a schedule-based announcement timestamp.

## Options

| Option | Description |
| --- | --- |
| `--no-api` | Skip Atom API call (omit `atom` data). |
| `--timeout` | Request timeout in seconds (default: 20). |
| `--raw` | Do not normalize Atom timestamps. |

## arXiv announcement schedule (summary)

From arxiv.org: submissions received by the 14:00 ET weekday deadline are generally announced at 20:00 ET; submissions after the deadline roll to the next announcement. arXiv posts daily announcement mailings Sunday–Thursday (no Friday/Saturday mailings). The `announcement_utc_est` value is computed from these public rules. For the live schedule and holidays, see the arXiv local time page and submission guidelines.

| Submission time (ET) | Announcement time (ET) |
| --- | --- |
| Mon 14:00 – Tue 14:00 | Tue 20:00 |
| Tue 14:00 – Wed 14:00 | Wed 20:00 |
| Wed 14:00 – Thu 14:00 | Thu 20:00 |
| Thu 14:00 – Fri 14:00 | Sun 20:00 |
| Fri 14:00 – Mon 14:00 | Mon 20:00 |

Schedule references: https://arxiv.org/localtime and https://arxiv.org/help/submit

## How it works

1. Fetches `/abs/<id>` and parses the submission history lines.
2. Converts each submission timestamp to UTC ISO8601.
3. Computes `announcement_utc_est` from the public arXiv announcement schedule (ET cutoff and 20:00 ET release time).
   Schedule references: https://arxiv.org/localtime and https://arxiv.org/help/submit
4. Calls the Atom API once for `published` and `updated` timestamps.

## Limitations

- `announcement_utc_est` is an estimate; moderation holds and holidays can shift announcements.
- HTML parsing is regex-based and may need updates if arXiv changes page structure.
- Atom `published` is the first submission time, not a journal publication date.
