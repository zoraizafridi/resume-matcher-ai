# On-Call Runbook

## Drift alerts (proposed: monitoring is not yet built)

| Alert | Definition | Threshold | First action |
| --- | --- | --- | --- |
| Unknown skills | Requested job skills not in the taxonomy, over 24 h | > 15% | Review new terms and update the taxonomy |
| Score drift | PSI over 10 score bins, weekly vs. launch baseline, at least 500 requests | > 0.20 | Check job mix and recent changes |
| Latency | p95 of `/api/v1/match` over 5 min | > 200 ms | Check load, then switch to deterministic mode |

Also alert if 5xx responses exceed 1% over 5 minutes.

## Emergency switch (target: 30 seconds)

Turns off TF-IDF and the LLM. Skill matching, experience and the cap stay on. Scores change, so tell recruiters.

1. Stop the server with `Ctrl+C`.
2. Restart in deterministic mode.

PowerShell:

```
$env:MATCHER_MODE="deterministic_only"
python -m uvicorn src.matcher.api.main:app
```

Linux or macOS:

```
MATCHER_MODE=deterministic_only python -m uvicorn src.matcher.api.main:app
```

## Verify (second terminal)

```
curl.exe -s http://127.0.0.1:8000/healthz
curl.exe -s http://127.0.0.1:8000/api/v1/match -H "Content-Type: application/json" -d "@sample_request.json"
```

On Linux or macOS use `curl`. Expect `"status":"ok"`, `"model_version":"hybrid-v1.0-deterministic"`, HTTP 200 and `docker` in `missing_required`.

## Return to normal
Stop the server, run `Remove-Item Env:MATCHER_MODE`, restart, and check that `/healthz` shows `hybrid-v1.0`.

## Version rollback
Use if deterministic mode does not fix the problem. Requires a previous release tag.

```
git fetch --tags
git tag --list
git switch --detach <last-good-tag>
pip install -r requirements.txt
python -m pytest
python -m uvicorn src.matcher.api.main:app
```

Do not deploy if tests fail. Run the verification above. `v1.0.0` is the first release, so until a second release exists, use deterministic mode.

## After the incident
Record the time, trigger, affected requests, action taken and owner. Ask a recruiter to re-check decisions made during the incident, and add a regression test before redeploying.
