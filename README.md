# Bursary Tracker

[![tests](https://github.com/isaacmasilo218-hash/bursary-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/isaacmasilo218-hash/bursary-tracker/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

A command-line tool for keeping track of bursary applications: deadlines, which documents are ready, and where each application stands.

Bursary season is a pile of deadlines, certified copies and motivation letters spread across many providers. I wanted one place that tells me **what is due next** and **what is still missing**, so nothing gets missed.

It uses only the Python standard library, so there is nothing to install beyond Python itself.

## Try it in 30 seconds

```bash
git clone https://github.com/isaacmasilo218-hash/bursary-tracker.git
cd bursary-tracker

# Use a throwaway file so the demo never touches real data
python -m bursary_tracker --file /tmp/demo.json demo
python -m bursary_tracker --file /tmp/demo.json list
python -m bursary_tracker --file /tmp/demo.json summary
```

To install the `bursary-tracker` command instead: `pip install .`

## Features

- **Deadline awareness**: sorted by soonest deadline, coloured red / yellow / green by urgency, and counted in days.
- **Document checklist**: every bursary starts with the documents South African providers usually ask for (certified IDs, results, proof of income, motivation letter and so on). Tick them off as you go, or add your own.
- **Status pipeline**: `researching` → `preparing` → `submitted` → `interview` → `awarded` / `rejected`. Once you have submitted, it stops nagging you about the deadline.
- **Friendly dates**: type `2027-01-31`, `31/01/2027` or `31 Jan 2027`.
- **Dashboard**: one `summary` command shows progress, upcoming deadlines and the total value of what you have applied for.
- **Export**: CSV or a Markdown table.
- **Safe storage**: your data is a readable JSON file, written atomically so a crash cannot corrupt it.

## Usage

```bash
bursary-tracker add "Engineering Bursary" --provider "Acme Mining" \
    --deadline 2027-01-31 --amount 120000 --url https://example.org/apply

bursary-tracker list                 # open applications, soonest first
bursary-tracker list --all           # include submitted / awarded / rejected
bursary-tracker show 1               # details + document checklist
bursary-tracker check 1 1 2 3        # tick off documents 1, 2 and 3
bursary-tracker todo 1 "Reference letter from principal"
bursary-tracker status 1 submitted
bursary-tracker summary
bursary-tracker export --format markdown -o bursaries.md
bursary-tracker remove 1 --yes
```

Run `bursary-tracker --help` or `bursary-tracker <command> --help` for every option.

Your data lives in `~/.bursary-tracker/bursaries.json`. Point it somewhere else with `--file` (before the command) or the `BURSARY_TRACKER_FILE` environment variable. Colours switch off automatically when output is piped, or if `NO_COLOR` is set.

### Example output

```text
$ bursary-tracker list
ID  Bursary                          Provider            Deadline    Due       Status       Docs  Per year
--  -------------------------------  ------------------  ----------  --------  -----------  ----  ---------
1   Sample Engineering Bursary       Example Mining Co   2026-12-07  5 days    preparing    5/8   R 120 000
2   Sample Computer Science Bursary  Example Bank        2026-12-23  21 days   preparing    3/8   R 95 000
3   Sample Merit Award               Example Foundation  2027-01-31  60 days   researching  0/8   R 60 000
4   Sample Industry Scholarship      Example Telecom     2027-04-01  120 days  researching  0/8   R 150 000

$ bursary-tracker show 1
#1  Sample Engineering Bursary
  Provider : Example Mining Co
  Status   : preparing
  Deadline : 2026-12-07 (5 days)
  Per year : R 120 000

Documents (5/8) [######....]
   1. [x] Certified copy of your ID
   2. [x] Certified copy of parent/guardian ID
   3. [x] Latest school results or academic transcript
   4. [x] Proof of household income
   5. [x] Proof of residence
   6. [ ] Motivation letter
   7. [ ] CV
   8. [ ] Proof of acceptance or registration
```

## How it is built

```text
bursary_tracker/
  models.py    Bursary dataclass: validation, deadline/urgency logic, checklist helpers
  storage.py   JSON persistence with atomic writes and clear errors on corrupt files
  display.py   ANSI colours, aligned tables, Rand formatting
  cli.py       argparse commands; each one is a small function (args, store, today, out) -> exit code
tests/         37 unit tests (unittest)
```

A few decisions worth explaining:

- **Logic is separate from output.** `models.py` knows nothing about the terminal, so deadline and urgency rules are tested directly without capturing any printed text.
- **Time and output are injected.** `main()` accepts `today` and the output streams. Tests pin the date to a fixed day, so "5 days left" never changes depending on when the tests run.
- **Corrupt data is never overwritten.** If the JSON file cannot be read, the tool stops with a clear error instead of replacing it with an empty list.
- **Writes are atomic.** Data is written to a temporary file and then swapped into place with `os.replace`.
- **Colour never breaks alignment.** Column widths are measured on plain text, and colour codes are added after padding.
- **Destructive actions need confirmation.** `remove` only deletes when you add `--yes`.
- **No dependencies.** `argparse`, `json`, `csv`, `dataclasses` and `datetime` cover everything, which keeps it easy to run anywhere and easy to read.

## Running the tests

```bash
python -m unittest discover -v
```

The same command runs on Python 3.10 to 3.13 through GitHub Actions on every push.

## Ideas for next

- Reminder command that prints anything due in the next N days (handy in a daily shell login or cron job)
- Attach file paths to checklist items so each document points at its scan
- Import from CSV
- A small web or terminal UI on top of the same models and storage

## Licence

MIT. See [LICENSE](LICENSE).
