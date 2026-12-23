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

`tests/test_gitlab_example.py` parses this YAML, checks that the report paths match the artifacts,
and runs the configured CLI command against all five scenarios. The example has not yet run in a
GitLab project, so there is no pipeline link or GitLab version to report. Before using it, validate
the file with [GitLab CI Lint](https://docs.gitlab.com/ci/yaml/lint/).
