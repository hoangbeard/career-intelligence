# Demo data

A complete, fictional data root for trying career-intelligence. Every person, company and
job here is made up. Any resemblance to real ones is a coincidence.

```bash
cp -R examples/demo-data /tmp/career-intelligence-demo
export CAREER_INTELLIGENCE_DATA=/tmp/career-intelligence-demo
```

`jobs/globex-cloud/` is real output from the `jd-pipeline` skill (run with
Codex on 2026-10-17); its overview `README.md` and apply link were added
later. Then ask your agent: "analyze the JD in examples/jds/acme-fintech-cloud-security.md".
