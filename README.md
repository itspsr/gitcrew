# GitCrew

[Project overview](https://itspsr.github.io/work/gitcrew.html)

<img src="logo.svg" width="88" height="88" alt="GitCrew logo">

![GitCrew workflow](workflow.svg)

[Project website](https://itspsr.github.io/gitcrew/) · [Releases](https://github.com/itspsr/gitcrew/releases)

GitCrew is a Python CLI for running, testing, pushing, deploying, and verifying a Git project. It has five dedicated agents and requires Python 3.9+ and Git. The CLI has no third-party Python dependencies.

| Agent | Responsibility |
| --- | --- |
| Run | Runs the configured build or bounded startup smoke check. |
| Test | Runs the configured test suite and stops the workflow on failure. |
| Push | Pushes the tested commit to the selected branch using a normal Git push. |
| Deploy | Confirms the remote branch points to the tested commit, then runs your deployment command. |
| Verify | Checks the remote branch and polls the live health endpoint for the tested commit. |

## Install

Download the Python wheel from the [latest release](https://github.com/itspsr/gitcrew/releases/latest), then install it and check the command.

```sh
python -m pip install ./gitcrew-0.2.0-py3-none-any.whl
gitcrew --help
```

## Set up a project

1. Copy `gitcrew.example.json` into the project as `gitcrew.json`.
2. Replace the example command arrays with commands that work in your repository. Install project dependencies separately. The run command should exit on its own. Tests and builds should place generated files in ignored directories.
3. For releases, configure the deployment command to deploy the commit in the `GITCREW_COMMIT` environment variable and wait for the provider to accept the deployment. Use your existing Git credentials and the deployment provider's normal credential mechanism. Run commands only from repositories and configuration you trust.
4. Configure your deployed application to return an HTTP success response with a JSON body like `{"commit":"<full deployed Git commit SHA>"}` at its health URL. Populate the value from the artifact's build or deployment metadata. The endpoint should return a failure status when required application dependencies are unhealthy.
5. Commit the project changes, including the configuration if it lives in the repo. Keep the working tree clean.

## Use it

```sh
gitcrew check --repo .
gitcrew release --repo . --remote origin --branch main
gitcrew verify --repo . --remote origin --branch main
```

`check` runs the first two agents locally. `release` runs all five in order. `verify` repeats the remote and live checks for the current commit. To run checks daily, schedule `check` in your CI after checkout and dependency installation.

A workflow stops at the first failure. A successful push remains on the remote if deployment or live verification later fails. If the deploy provider is still starting the app when the health checks expire, rerun `verify` after the deployment becomes ready. Verification covers the remote commit and whatever the configured health endpoint measures.

![Sample terminal output from a successful GitCrew release](terminal-demo.svg)

## License and contributions

GitCrew is free to use, modify, and redistribute under the [MIT License](LICENSE). It requires no AI API key or subscription. Your hosting provider may charge for deployment.

Bug reports and pull requests are welcome. Include the GitCrew command, your Python and Git versions, and a minimal reproduction for bugs. Remove credentials and private URLs from shared logs.
