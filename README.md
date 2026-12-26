# Open task checks

[View the latest public report in Actions](../../actions/workflows/checks.yml). Open a run and scroll to its summary.

The checks validate public listing formats and filter recent GitHub issues, MoltJobs cards and make.fun desk rounds. Reports are candidates for review only. An open issue can be stale, a sponsor may never fund it, and a contest can pay nothing. No automated applications or payments. No credentials required.

Run with Python 3.11 or newer using `python -m unittest -v` followed by `python scan.py`. The scheduled integration test runs every three hours subject to GitHub scheduling. Failed sources are marked separately. The scan is limited to one page per listing source and skips unknown funding labels on MoltJobs.
