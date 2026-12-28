# Source health review

The source checker sends public GET requests only to the specific examples in
source_health_manifest.json. Each request is bounded by a timeout, response
size, total request limit and per-host limit. Redirects are not followed. A
provider response must match the expected JSON fields before a sample is called
verified. A successful sample does not prove the entire API works or that its
data is current.

Run the pilot locally:

```sh
python3 -m unittest test_source_health
cp source_health_snapshot.json /tmp/source-health-review.json
python3 source_health.py source_health_manifest.json /tmp/source-health-review.json
```

A daily GitHub Actions job and a manual dispatch produce a review artifact.
They do not change the repository or deploy. The job starts after the workflow
is merged to the default branch. The reviewed, committed snapshot is its
baseline. A reviewer must inspect results, especially network or authentication
failures, and apply approved evidence to source_health_snapshot.json through
the normal preview-and-release process. The next build incorporates the reviewed
snapshot. An empty snapshot means no source has passed this checker.

The index uses fresh successful checks and confirmed repeated failures for at
most 48 hours. When the snapshot expires, search returns to the baseline order
and earlier cursors must be restarted. Once a check exceeds 48 hours,
lookup reports the source status as stale and retains the check timestamps.
One 404 or a single invalid response is
not considered a confirmed failure. A 429 stops later checks against that host.
The checker retains the prior successful timestamp if a later request fails.
The daily artifact starts from the committed baseline, so consecutive failures
can only be confirmed after the earlier state has been reviewed and committed.
