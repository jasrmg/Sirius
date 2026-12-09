# Sirius

Reusable workflows for a trunk-based pipeline. The consumer keeps a Dockerfile and three short callers. Pin every `uses` line to a commit SHA of this repository.

`run_test` and `run_deploy` default to true. Set either to `false` to skip that job.

## Validation

Runs on a pull request. The list title is set here.

```yaml
name: Validation
run-name: PR ${{ github.event.pull_request.number }} • ${{ github.event.pull_request.title }}

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  packages: write

jobs:
  validate:
    uses: jasrmg/Sirius/.github/workflows/pipeline-validation.yml@<sha>
    with:
      image_name: smartport
      test_command: npm run test:e2e -- tests/public.spec.js
      deploy_command: ./deploy.sh
      run_deploy: false
```

## CI

Runs after a merge to `main`.

```yaml
name: CI
run-name: build ${{ github.run_number }} • ${{ github.event.head_commit.message }}

on:
  push:
    branches: [main]

permissions:
  contents: write
  packages: write

jobs:
  ci:
    uses: jasrmg/Sirius/.github/workflows/pipeline-ci.yml@<sha>
    with:
      image_name: smartport
      test_command: npm run test:e2e -- tests/public.spec.js
      deploy_command: ./deploy.sh
      run_deploy: false
```

`contents: write` is what pushes the `vX.Y.Z` git tag when the version changed. Keep the squash title as `feat:`, `fix:`, or a breaking-change title. That title is the commit this workflow scores.

### Deploying from CI

With `run_deploy: true`, the deploy job runs in a GitHub Environment. Name it with `deploy_environment`. When it is empty, the job uses `environment`. The command sees that name as `ENVIRONMENT`. A separate `deploy_environment` lets the tests run as `qat` while the deploy runs in an environment such as `production`.

Put the deploy secrets in that GitHub Environment. List their names in `deploy_secrets`, separated by commas, and add `secrets: inherit` to the caller job. The command reads each one as an environment variable with the same name. Names that start with `GITHUB_` or `RUNNER_`, and `PATH`, `BASH_ENV`, `NODE_OPTIONS`, `IMAGE`, and `ENVIRONMENT`, are refused. A listed secret with no value fails the job before the command runs.

```yaml
    with:
      image_name: myapp
      environment: qat
      run_deploy: true
      deploy_environment: production
      deploy_secrets: API_TOKEN,API_PROJECT
      deploy_command: bash scripts/deploy.sh
    secrets: inherit
```

### Pipeline result

The validation and CI templates end with a job named `Task - Pipeline result`. It fails when the version, build, or test job did not succeed. GitHub treats a skipped required check as a pass, so a failed build would otherwise let the skipped test through. Require `<caller job> / Task - Pipeline result` in a branch ruleset instead of the other task names. A test job that was turned off with `run_test: false` is allowed to be skipped.

## CD

Manual deploy of a digest the main build already pushed. The list title is `deploy uat` or `deploy prod`.

```yaml
name: CD
run-name: deploy ${{ inputs.environment }}

on:
  workflow_dispatch:
    inputs:
      environment:
        type: choice
        options: [uat, prod]
      image_digest:
        description: sha256 and 64 hex characters
        required: true
      deploy_command:
        description: Command that deploys IMAGE
        required: true
        default: ./deploy.sh

permissions:
  contents: read
  packages: read

jobs:
  deploy:
    uses: jasrmg/Sirius/.github/workflows/pipeline-cd.yml@<sha>
    with:
      image_name: smartport
      environment: ${{ inputs.environment }}
      image_digest: ${{ inputs.image_digest }}
      deploy_command: ${{ inputs.deploy_command }}
    secrets: inherit
```

The job uses a GitHub Environment named `uat` or `prod`. Put that environment's secrets there. The command receives `IMAGE` as `ghcr.io/<owner>/<image>@sha256:…` and `ENVIRONMENT` as `uat` or `prod`. A digest tagged only by a pull request is rejected.

## Prune

Optional. Deletes old versions of an image and keeps the newest ones. Run it on a schedule from the consumer, so the package does not grow without limit. `keep` defaults to 10.

```yaml
name: Prune images

on:
  workflow_dispatch:
  schedule:
    - cron: "17 3 * * 0"

permissions:
  packages: write

jobs:
  prune:
    uses: jasrmg/Sirius/.github/workflows/pipeline-prune.yml@<sha>
    with:
      image_name: smartport
      keep: 10
```

The package must already exist, so the first run waits until a pipeline has pushed an image. Keep enough versions that the digest you want to deploy is still there.
