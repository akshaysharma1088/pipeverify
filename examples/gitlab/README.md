# GitLab CI example

This job runs pipeverify against all five retail demo scenarios and publishes one JUnit XML report
per scenario.

## Try it

Use a GitLab project that contains the pipeverify repository. Copy this job file to the project root
as `.gitlab-ci.yml`, then commit and push it:

```sh
cp examples/gitlab/.gitlab-ci.yml .gitlab-ci.yml
git add .gitlab-ci.yml
git commit -m "Add the pipeverify GitLab CI example"
git push
```

The job uses Python 3.12, installs the project with its development dependencies, regenerates the
retail demo, and runs every scenario. The intentional BLOCK scenarios make the job return a nonzero
status after all reports have been written. GitLab displays the JUnit results in the pipeline's
Tests tab; the XML files are also available as downloadable job artifacts for one week.

## Validation

`tests/test_gitlab_example.py` parses the CI configuration, checks that the report paths match
the configured artifacts, and runs the CLI command against all five retail scenarios.

The GitLab CI configuration was validated using GitLab CI Lint, which confirmed that the YAML
syntax is valid.

Local validation was performed using Python 3.12 on Windows:
- Installed the project with its development dependencies.
- Generated the retail demo data.
- Executed all five retail scenarios.
- Generated and successfully parsed all five JUnit XML reports.
- Ran `python -m pytest tests/test_gitlab_example.py -v` successfully (1 passed).

A real GitLab pipeline execution and verification of report publication in the Tests tab
are pending maintainer verification.

Before using the example, validate the configuration with [GitLab CI Lint](https://docs.gitlab.com/ci/yaml/lint/).
