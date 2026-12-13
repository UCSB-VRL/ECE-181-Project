# Fall 2026 Project Instructions

This folder contains student's complete project. Keep **all project code and project files inside `Fall2026/`**. Do not put project code elsewhere in the repository.

## Suggested structure

Organize files so another person can quickly find the code, documentation, and results. For example:

```text
Fall2026/
├── README.md          # Project overview and complete run instructions
├── Instructions.md    # These organization and documentation guidelines
├── src/               # Source code
├── results/           # Result photos, plots, and other outputs to share
└── docs/              # Optional supporting documentation
```

Use folders that make sense for your project; the important thing is to keep everything for it under `Fall2026/`.

## Keep the code clean

- Use clear, consistent file, variable, and function names.
- Break longer programs into focused functions or modules, and avoid duplicating code.
- Remove unused code, temporary debugging output, and files that are not needed.
- Add brief comments or docstrings to explain non-obvious logic, important assumptions, and how to use key functions. Keep comments accurate as the code changes.
- Do not include passwords, API keys, personal information, or machine-specific paths.

## Document and run the project

Create a separate `Fall2026/README.md` as the project's main README. `Instructions.md` is only a guide; do not use it instead of the project README. Keep the project README up to date and include:

1. **Project title and summary** — what the project does and its goal.
2. **Contents** — a short guide to the important folders and files.
3. **Requirements** — software, language/runtime versions, libraries, hardware, or input files needed.
4. **Setup** — exact commands to install dependencies or prepare inputs, starting from the repository root. Keep dependency instructions and any dependency list/configuration file in `Fall2026/`.
5. **How to run** — exact commands to run the project, in order, and what output to expect. State which folder each command should be run from. Include any options or input-file steps needed.
6. **Results** — summarize the important results and link to photos, plots, or other outputs in `results/`.
7. **Limitations or notes** — explain relevant assumptions, known limitations, or anything needed to reproduce the results.

Before submitting, follow the README instructions from a clean setup if possible. Fix missing steps so someone unfamiliar with the project can run it without guessing.

## Save and describe results

- Put result photos, screenshots, plots, and other shareable outputs in `Fall2026/results/`.
- Use descriptive filenames (for example, `results/test-setup.jpg` or `results/output-plot.png`).
- Add captions or a short explanation in the README so each image or result has context. Link images with relative paths, such as `![Description](results/output-plot.png)`.
- Keep source code and required project assets; leave out caches, temporary files, and reproducible build output.