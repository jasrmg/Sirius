# Sirius

[![Release](https://img.shields.io/github/v/release/jasrmg/Sirius?style=for-the-badge&label=release)](https://github.com/jasrmg/Sirius/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=for-the-badge)](LICENSE)

[![Sirius, the four callers and the workflow each one runs](docs/sirius-pipeline.svg)](docs/sirius-pipeline.svg)

Sirius is a set of reusable GitHub Actions workflows for container apps. An app repository keeps its Dockerfile, a test command, and a few short caller files. Sirius works out the version, builds and pushes the image to GitHub Container Registry, runs the tests against that image, deploys, and tags the release.

An Android app calls a separate workflow. It builds a Flutter apk for one flavor, runs `flutter test`, and uploads that apk to Firebase App Distribution.

A Terraform repository calls a third workflow. It checks the formatting, validates and lints every folder that holds Terraform files, runs `terraform test`, and scans the configuration. Those checks need no cloud account. When the caller turns Azure on, the same workflow logs in with GitHub OIDC, plans on a pull request, updates one plan comment on each push, and applies on `main`. A manual run from `main` can destroy those folders when the caller also sets `run_destroy`.

A fourth workflow creates one Flowtify preview app per pull request. It checks out Carina, applies one preview state, and updates one comment with the live URL. Closing the pull request destroys that state. `run_azure` defaults to `false`, so the preview stays offline until the caller turns Azure on.

Used by [Flowtify](https://github.com/jasrmg/Flowtify), a Next.js app that deploys to Vercel from the CI workflow, and [SmartPort](https://github.com/jasrmg/SmartPort), a Django app that builds and tests with deploy turned off.

## What it does

- **Versions from commits.** The next `X.Y.Z` comes from the conventional commit subjects since the latest `vX.Y.Z` tag. Nobody edits a version file.
- **One image per run.** Every image tag carries the version, the pull request or build number, and the short commit. Tests and deploys use the image by digest.
- **Lint and scan when the caller asks.** A lint command runs before the build. After the push, Trivy scans the image by digest and fails on high or critical vulnerabilities that already have a fix. Both stay off until the caller sets them.
- **Promotion by digest.** CD deploys a digest that a main build pushed and rejects one that only a pull request built.
- **A gate that skipped jobs cannot pass.** `Task - Pipeline result` fails when a build or test failed, even if a later job was skipped.
- **Deploy secrets by name.** The caller lists secret names, the deploy job reads them from a GitHub Environment, and the values are never printed.
- **Pinned and checked.** Every pull request to this repository runs the unit tests, actionlint, and a policy check that rejects an action not pinned to a commit SHA.
- **Pruning.** A weekly workflow deletes old images and keeps the newest ones.
- **Android when the caller asks.** Validation, CI, and CD take `build: android`. The image jobs stay off and the apk jobs run. Leave `build` unset and the image jobs run as before.

## Add it to an app repo

Keep a Dockerfile and a test command. Add the caller files below and pin every `uses` line to the commit SHA of a [release](https://github.com/jasrmg/Sirius/releases) of this repository, with the version in a comment, for example `@<sha> # v1.0.0`. Dependabot reads that comment and opens a pull request when a newer release comes out. `run_test` and `run_deploy` default to true. Set either to `false` to skip that job.

### Validation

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
    uses: jasrmg/Sirius/.github/workflows/pipeline-validation.yml@<sha> # v1.0.0
    with:
      image_name: smartport
      test_command: npm run test:e2e -- tests/public.spec.js
      deploy_command: ./deploy.sh
      run_deploy: false
```

### CI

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
    uses: jasrmg/Sirius/.github/workflows/pipeline-ci.yml@<sha> # v1.0.0
    with:
      image_name: smartport
      test_command: npm run test:e2e -- tests/public.spec.js
      deploy_command: ./deploy.sh
      run_deploy: false
```

`contents: write` is what pushes the `vX.Y.Z` git tag when the version changed. Keep the squash title as `feat:`, `fix:`, or a breaking-change title. That title is the commit this workflow scores.

#### Deploying from CI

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

#### Pipeline result

The validation and CI templates end with a job named `Task - Pipeline result`. In validation it waits on the version, lint, build, scan, and test jobs. In CI it also waits on deploy and tag. It fails when any of them did not succeed. A skipped job passes only when it is allowed to skip: the tag job when the version did not change, lint when `lint_command` is empty, scan when `scan_image` is `false`, and test or deploy when `run_test` or `run_deploy` is `false`.

GitHub treats a skipped required check as a pass, so without this job a failed build would let a skipped test through. Require `<caller job> / Task - Pipeline result` in a branch ruleset instead of the other task names.

### CD

Manual deploy of a digest the main build already pushed. The list title is `deploy dev`, `deploy uat`, or `deploy prod`.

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
    uses: jasrmg/Sirius/.github/workflows/pipeline-cd.yml@<sha> # v1.0.0
    with:
      image_name: smartport
      environment: ${{ inputs.environment }}
      image_digest: ${{ inputs.image_digest }}
      deploy_command: ${{ inputs.deploy_command }}
    secrets: inherit
```

The job uses a GitHub Environment named `dev`, `uat`, or `prod`. Put that environment's secrets there. List the names the command needs in `deploy_secrets`, the same way CI does. The command receives `IMAGE` as `ghcr.io/<owner>/<image>@sha256:…` and `ENVIRONMENT` as the chosen name. A digest tagged only by a pull request is rejected.

Set `azure_login: true` when the command talks to Azure. The job then logs in with GitHub OIDC and reads `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, and `AZURE_SUBSCRIPTION_ID` from that environment. The caller grants `id-token: write` as well as `contents: read` and `packages: read`.

### Prune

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
    uses: jasrmg/Sirius/.github/workflows/pipeline-prune.yml@<sha> # v1.0.0
    with:
      image_name: smartport
      keep: 10
```

The package must already exist, so the first run waits until a pipeline has pushed an image. Keep enough versions that the digest you want to deploy is still there.

### Android

Set `build: android` on the validation, CI, or CD caller. The image jobs skip. The workflow builds a Flutter apk for `flavor`, runs `flutter test` when `run_test` is true, and uploads the apk to `tester_group`. `release_notes` defaults to the latest commit subject. CD uploads the apk and does not run the test.

Put the service account JSON in a repository secret named `FIREBASE_SERVICE_ACCOUNT` and pass that secret to the job. The workflow writes it to a file for the Firebase CLI and does not print it. A caller that leaves `build` unset keeps the container jobs and does not need this secret.

```yaml
name: Validation
run-name: PR ${{ github.event.pull_request.number }} • ${{ github.event.pull_request.title }}

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  actions: write

jobs:
  validate:
    uses: jasrmg/Sirius/.github/workflows/pipeline-validation.yml@<sha>
    with:
      build: android
      flavor: dev
      firebase_app_id: "1:000000000000:android:abcdef0123456789"
      tester_group: my-dev
    secrets:
      FIREBASE_SERVICE_ACCOUNT: ${{ secrets.FIREBASE_SERVICE_ACCOUNT }}
```

CI uses `pipeline-ci.yml` with the qat flavor, app id, and group. CD uses `pipeline-cd.yml` with `dev`, `uat`, or `prod`. Require `<caller job> / Task - Pipeline result` in a branch ruleset. For an android run the gate waits on the apk build, the apk test, and the upload, and it allows the image jobs to stay skipped.

### Terraform

Call `pipeline-terraform.yml` from a pull request. The workflow reads the Terraform version from `terraform_version_file`, because `hashicorp/setup-terraform` installs the latest release unless it is told a version. It then lists every folder that holds a `.tf` file and skips hidden folders such as `.terraform`. A new module is checked without editing the caller.

- `format` runs `terraform fmt -check -recursive` over the repository.
- `check` runs once for each folder: `terraform init -backend=false`, `terraform validate`, `tflint` with the config in `tflint_config`, and `terraform test`.
- `scan` runs a Trivy configuration scan and fails on findings at `scan_severity`.
- `Task - Pipeline result` fails when any of them did not succeed. The workflow also fails when the version file is missing or the repository has no Terraform files, so an empty check cannot pass.

The offline jobs use no cloud credentials. A `terraform test` that needs a real provider fails, so tests use `mock_provider`. `run_azure` defaults to `false`, so a caller that leaves it unset keeps the offline path.

When `run_azure` is `true`, the caller lists the root folders in `azure_directories`. Modules are refused. The workflow logs in with `azure/login` and GitHub OIDC, then runs `terraform init` against an Azure Storage backend. Pull request plan uses secret `AZURE_PLAN_CLIENT_ID`. Apply and destroy use secret `AZURE_APPLY_CLIENT_ID`. Tenant, subscription, and state storage names come from `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `STATE_RESOURCE_GROUP`, and `STATE_STORAGE_ACCOUNT`. Pass those with `secrets: inherit`. GitHub does not allow a reusable workflow input to read `secrets`. The matching inputs remain a fallback when a caller still passes them. `AZURE_CLIENT_ID` remains a fallback when a caller still uses one shared id. Each listed folder needs a `backend "azurerm"` block. On a pull request it plans those folders and writes one comment, found later by `comment_marker` and updated on the next push. Fork pull requests skip the Azure jobs. On a push to `main` it plans again and applies, in a GitHub Environment named by `apply_environment`. Apply runs platform folders first. `state_key` overrides the default `<directory>.tfstate` blob name and is allowed only with one directory, so a later preview workflow can keep one state per pull request. Names in `tf_var_secrets` are copied to `TF_VAR_` variables and never printed. Write each name the way the Terraform variable is spelled. GitHub stores secret names in upper case, so the workflow ignores case when it finds the secret and keeps your spelling for Terraform. Pass secrets with `secrets: inherit` when `tf_var_secrets` is set.

When `run_destroy` is also `true`, a `workflow_dispatch` run from `main` destroys the listed folders. Destroy needs `run_azure`. It uses the same GitHub Environment and the same concurrency group as apply, so the two cannot run together. Destroy runs workload folders first and platform folders last, because a workload can read platform state. Each folder is planned with `terraform plan -destroy`, then that plan is applied. A push to `main` still applies and does not destroy. `run_destroy` defaults to `false`, so existing callers stay on the apply path.

The caller grants `contents: read`, `id-token: write` and `pull-requests: write`, even when `run_azure` is `false`, because GitHub checks the permissions of every job in a called workflow before it starts any of them. Inside the workflow only `plan`, `apply`, and `destroy` receive `id-token: write`, and only `comment` receives `pull-requests: write`. The offline jobs get a read-only token.

`Task - Pipeline result` still waits only on the offline jobs. Leave the Azure jobs out of the required check until they have passed once.

```yaml
name: Validation
run-name: PR ${{ github.event.pull_request.number }} • ${{ github.event.pull_request.title }}

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  id-token: write
  pull-requests: write

jobs:
  validate:
    uses: jasrmg/Sirius/.github/workflows/pipeline-terraform.yml@<sha>
```

Require `validate / Task - Pipeline result` in a branch ruleset.

### Preview

Call `pipeline-preview.yml` from the app repository after the validation job has produced an image digest. The workflow checks out `carina_repository` at `carina_ref` and reads the Terraform version from that checkout. `preview_action` is `apply`, `destroy`, or `cleanup`.

`apply` creates one container app for `pull_request_number`, using state blob `flowtify-pr-<n>.tfstate`, then updates one pull request comment found by `comment_marker`. `destroy` removes that one state and changes the comment to say the preview was removed. `cleanup` lists leftover `flowtify-pr-*.tfstate` blobs and destroys the ones whose pull request is no longer open.

`run_azure` defaults to `false`. The workflow checks the inputs and records that Azure is off. Fork pull requests stay out of the caller. When `run_azure` is `true`, the caller supplies the Azure login ids, the state storage names, and `tf_var_secrets`. `image` and `pull_request_number` are passed as workflow inputs, so they are not secrets. The caller grants `contents: read`, `id-token: write`, and `pull-requests: write`.

```yaml
preview:
  needs: validate
  uses: jasrmg/Sirius/.github/workflows/pipeline-preview.yml@<sha>
  with:
    run_azure: false
    preview_action: apply
    image: ${{ needs.validate.outputs.image }}
    pull_request_number: ${{ github.event.pull_request.number }}
  secrets: inherit
```

## Inputs and outputs

| Input | Workflow | Default | Purpose |
| --- | --- | --- | --- |
| `build` | validation, CI, CD | `container` | `container` runs the image jobs. `android` runs the apk jobs |
| `image_name` | validation, CI, CD, prune | empty | Name under `ghcr.io/<owner>/`. Required when `build` is `container` |
| `dockerfile` | validation, CI | `Dockerfile` | Dockerfile path in the caller repository |
| `context` | validation, CI | `.` | Docker build context |
| `run_test` | validation, CI | `true` | Run `test_command` for a container build, or `flutter test` for an android build |
| `test_command` | validation, CI | empty | Command for the test job. It sees `IMAGE` and `ENVIRONMENT` |
| `lint_command` | validation, CI | empty | Command run before the build. Empty skips the job |
| `scan_image` | validation, CI | `false` | Scan the pushed image with Trivy |
| `scan_severity` | validation, CI, terraform | `HIGH,CRITICAL` | Severities that fail the scan. An image scan ignores unfixed vulnerabilities |
| `run_deploy` | validation, CI | `true` | Run `deploy_command` after the tests |
| `deploy_command` | validation, CI, CD | empty | Command that deploys the image. It sees `IMAGE` and `ENVIRONMENT` |
| `environment` | validation, CI, CD | `dev` in validation, `qat` in CI | `ENVIRONMENT` for the commands. In CD it is `dev`, `uat`, or `prod` |
| `deploy_environment` | CI | empty | GitHub Environment for the deploy job. Falls back to `environment` |
| `deploy_secrets` | CI, CD | empty | Secret names passed to `deploy_command` |
| `azure_login` | CD | `false` | Log in to Azure with GitHub OIDC before `deploy_command` |
| `image_digest` | CD | empty | `sha256:` and 64 hex characters from a main build. Required when `build` is `container` |
| `keep` | prune | `10` | Image versions to keep |
| `flavor` | validation, CI, CD | empty | Flavor passed to `flutter build` when `build` is `android` |
| `firebase_app_id` | validation, CI, CD | empty | Firebase Android app id for that flavor |
| `tester_group` | validation, CI, CD | empty | App Distribution group that receives the apk |
| `release_notes` | validation, CI, CD | empty | Android upload notes. Empty uses the latest commit subject |
| `flutter_version` | validation, CI, CD | `3.38.7` | Flutter SDK version for an android build |
| `terraform_version_file` | terraform | `.terraform-version` | File in the caller repository that holds the Terraform version |
| `tflint_version` | terraform | `v0.66.0` | TFLint version to install |
| `tflint_config` | terraform | `.tflint.hcl` | TFLint config file in the caller repository |
| `run_scan` | terraform | `true` | Scan the Terraform configuration with Trivy |
| `run_azure` | terraform | `false` | Log in to Azure, plan on a pull request, and apply on `main` |
| `run_destroy` | terraform | `false` | Destroy the listed folders on a manual run from `main`. Needs `run_azure` |
| `azure_directories` | terraform | empty | Root folders to plan, apply, or destroy, separated by commas |
| `azure_client_id` | terraform | empty | Fallback application client id for GitHub OIDC login. Prefer secret `AZURE_CLIENT_ID` |
| `azure_plan_client_id` | terraform | empty | Fallback application client id for pull request plan login. Prefer secret `AZURE_PLAN_CLIENT_ID` |
| `azure_apply_client_id` | terraform | empty | Fallback application client id for apply and destroy login. Prefer secret `AZURE_APPLY_CLIENT_ID` |
| `azure_tenant_id` | terraform | empty | Fallback Microsoft Entra tenant id. Prefer secret `AZURE_TENANT_ID` |
| `azure_subscription_id` | terraform | empty | Fallback Azure subscription id. Prefer secret `AZURE_SUBSCRIPTION_ID` |
| `backend_resource_group` | terraform | empty | Fallback resource group of the state storage account. Prefer secret `STATE_RESOURCE_GROUP` |
| `backend_storage_account` | terraform | empty | Fallback storage account that holds Terraform state. Prefer secret `STATE_STORAGE_ACCOUNT` |
| `backend_container` | terraform | `tfstate` | Blob container that holds Terraform state |
| `state_key` | terraform | empty | Optional state blob name. Empty uses `<directory>.tfstate` |
| `comment_marker` | terraform | `sirius-terraform-plan` | Marker for the one pull request comment that is updated |
| `tf_var_secrets` | terraform | empty | Terraform variable names filled from secrets of the same name |
| `apply_environment` | terraform | `terraform` | GitHub Environment for the apply and destroy jobs |
| `run_azure` | preview | `false` | Log in to Azure and apply or destroy the preview |
| `preview_action` | preview | required | `apply`, `destroy`, or `cleanup` |
| `image` | preview | empty | Flowtify image pinned by digest. Required for `apply` |
| `pull_request_number` | preview | empty | Pull request number. Required for `apply` and `destroy` |
| `carina_repository` | preview | `jasrmg/Carina` | Terraform repository that holds the preview folder |
| `carina_ref` | preview | `main` | Carina ref to apply |
| `terraform_directory` | preview | `workloads/flowtify-preview` | Preview folder inside Carina |
| `comment_marker` | preview | `sirius-flowtify-preview` | Marker for the one preview comment that is updated |
| `tf_var_secrets` | preview | empty | Terraform variable names filled from secrets of the same name |

Validation and CI return three outputs: `tag`, `digest`, and `image`, which is `ghcr.io/<owner>/<name>@sha256:…`.

## Versions and image tags

The latest release is the newest git tag `vX.Y.Z`. The workflow reads the commit subjects since that tag. With no tag yet, the first version is `0.1.0`.

| Commit subject | Bump |
| --- | --- |
| `fix:`, `perf:` | patch |
| `feat:` | minor |
| `!` after the type (`feat!:`) or a `BREAKING CHANGE:` footer | major |
| `refactor:`, `build:`, `ci:`, `docs:`, `style:`, `test:`, `chore:`, `revert:` | none |

The types follow [Conventional Commits](https://www.conventionalcommits.org/). `ref:` still works as a short form of `refactor:`. A subject that matches none of these gives no bump.

A pull request is scored by its own commits, so its image shows the version the merge would produce. On `main` the same rules run against the commits just merged, and CI pushes the git tag when the number changes. Sirius uses those rules on its own `main` too: a push tags and publishes the next release when the commits call for one, and a `docs`, `ci`, or `chore` merge leaves the version where it is.

| Event | Image tag |
| --- | --- |
| Pull request | `v<version>-pr<number>-<short-sha>` |
| Merge to `main` | `v<version>-build<run-number>-<short-sha>` |

## Checks in this repo

Every pull request to Sirius runs the `Check` workflow:

- **Unit tests** for the version calculator, the digest check, the policy check, the deploy-secrets script, the result gate, the Android distribution check, the Firebase service account writer, the Terraform folder finder, and the Azure plan helpers: `python3 -m unittest discover -s tests -v`.
- **Policy check** with `python3 src/policy_check.py`. A remote action must be pinned to a 40-character commit SHA, each workflow must set its own permissions, and a run script must not read a secret.
- **actionlint** over every workflow.

The workflows live in `.github/workflows`, the scripts they run in `src`, and the unit tests in `tests`.

## License

MIT. See [LICENSE](LICENSE).
