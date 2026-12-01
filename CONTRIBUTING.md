# Contributing to MIND

This guide describes the contribution process and the expectations for anyone wishing to contribute to MIND. Please read it before starting any work.

## General Process

Contributing to MIND normally follows these steps:

1. Open a [contribution request](https://github.com/Casvt/MIND/issues/new?template=3_contribute_request.yml) describing the change you want to make. This is mandatory and must be approved before you start working on the implementation.
2. Once approved, implement the change locally and test it thoroughly.
3. When the work is ready, open a pull request against the development branch. Include a short summary of the changes and a link to the original contribution request issue.
4. The pull request will be reviewed. Changes may be requested before it is merged.
5. Once the changes have been approved and merged, the contribution is complete.

The contribution request is important. It allows maintainers to assess whether a proposed change is wanted, discuss the intended behaviour and implementation, avoid duplicate work and it offers a place for questions to be asked during development. **Do not skip this step simply because you believe your proposed change would be useful or straightforward.**

### If you have already completed the work

If you have already implemented a change without first opening and obtaining approval for a contribution request, do not open a contribution request retroactively. Open a pull request directly instead. At that point, the implementation already exists, so a separate request to approve work that has already been done serves little purpose. However, this does not mean that the contribution request is optional or that skipping it is an acceptable alternative to following the guidelines. You were expected to read and follow this guide before starting work.

By starting development without an approved contribution request, you accept the risk that your work may be rejected instantly due to problems in the PR that could've been avoided by creating a contribution request.

**If you have not started development yet, there is no exception: open a contribution request and wait for approval first.**

## Local Development

After a contribution request has been accepted, you can start working locally.

There are Python requirements in the requirements.txt and requirements-dev.txt files that you should have installed. You can install them with the following command:

```bash
python3 -m pip install -r requirements.txt -r requirements-dev.txt
```

As for development tools, there are four:
1. Mypy for type checking, on top of Pylance
2. autopep8 for formatting
3. isort for management of import statements
4. unittest for running the unit tests

You can run the tools with the following commands:

1. **Mypy**:
```bash
mypy --explicit-package-bases .
```
2. **autopep8**:
```bash
autopep8 --recursive --in-place .
```
3. **isort**:
```bash
isort .
```
4. **unittest**:
```bash
python3 -m unittest discover -s ./tests -p '*.py'
```

Visual Studio Code is the editor used mostly for this project, but it is not a requirement to use it. A VSC Workspace settings file is included to help with setting up the usage of these tools with integration into VSC, assuming the accompanying extensions of these tools are installed. There is also a .pre-commit-config.yaml file that configures pre-commit hooks, if you have that installed and want to use it. It runs the four tools before a commit.

## Strict Rules

The following rules should always be respected:

1. MIND should support Python 3.8 and newer.
2. The application should remain compatible with Linux, macOS, Windows, and the Docker container. The web-UI should remain compatible with modern versions of Chromium-based browsers, FireFox and Safari.
3. The relevant tests should pass before a change is submitted.
4. Changes should stay focused on the issue or feature being worked on and should not introduce unrelated behaviour changes.

## Styling Guide

The backend styling guide is not enforced as a hard rule in every case, but contributors should try to follow it as much as possible. Running autopep8 and isort usually covers most of the mechanical formatting concerns.

The main conventions are:

1. Indentation is done with 4 spaces. Not using tabs.
2. Use type hints as much as possible. If you encounter an import loop because something needs to be imported for type hinting, utilise [`typing.TYPE_CHECKING`](https://docs.python.org/3/library/typing.html#typing.TYPE_CHECKING).
3. Give backend functions docstrings that describe what they do, what inputs they expect, which errors they may raise, and what they return. The docstrings use the [Google style](https://google.github.io/styleguide/pyguide.html#383-functions-and-methods).
4. Keep imports sorted and grouped consistently.
5. Keep lines reasonably short and readable, with the project’s existing style in mind. We aim for lines that are at most 80 characters long.
