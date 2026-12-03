# VCS Pupil Records

Records marks, grades and attendance. Needs Python 3.8+ only.

    python vcs.py                  # start the menu
    python -m unittest -v          # run tests

Data is saved in `vcs.db` in the folder you run it from. Back this file up regularly.

## Grading
Edit `GRADE_SCALE`, `DIVISIONS` and `CORE` at the top of `vcs.py` to match school policy.
Aggregate and division appear only when all four core subjects have marks.

## Privacy
Pupil data must not go to GitHub. `.gitignore` excludes database and CSV files.