# Publish and submit

## Check your copy

- Extract the ZIP. Open a terminal in the directory with `main.py` and `README.md`.
- Follow the README setup, then run `python -m unittest discover -v` with the virtual environment active.
- Run a benchmark on your computer if possible. Keep the bundled measurements attributed to the original Linux environment. Save any additional evidence under a different name and describe your machine.
- Follow your course rules for student identification and acknowledgement of assistance. Review the files before making them public. Keep passwords, tokens and private data out of the repository.

## Option A — GitHub website

1. Sign in at [GitHub](https://github.com/new). Create a public repository named `RAMForge` or another available name. Leave the initial README, license and gitignore options empty.
2. In the empty repository, choose the link to upload an existing file. Drag the extracted project contents, including folders, into the upload area. Keep `main.py` and `README.md` at repository root. Include the hidden `.gitignore` if your file browser allows it. Exclude your virtual environment and caches.
3. Commit the upload. Open the repository in a signed-out window. Check that the screenshots and graphs render and the GIF opens.
4. Copy the public repository URL and submit it through your course portal before the instructor's deadline.

## Option B — Git and GitHub CLI

Run these commands in the extracted source folder. They require Git and the GitHub CLI with your own account. The last command creates a public repository and pushes the commit.

```bash
git init -b main
git add .
git status --short
git commit -m "Implement RAMForge shared-memory desktop benchmarks"
gh auth login
gh repo create RAMForge --public --source=. --remote=origin --push
```

If you use the separate Git bundle, restore its existing commit first with `git clone RAMForge.bundle RAMForge` in an empty working directory. Then run `cd RAMForge` and `git remote remove origin` to detach the local bundle path. Skip initialization and commit for an unchanged clone. Run the two GitHub CLI commands above.

## Evidence by assignment task

| Task | Where to look |
|---|---|
| GUI and hardware allocation | `gui.py`, `hardware.py`, `telemetry.py`, `screenshots/` |
| Shared memory | `shared_engine.py`, aliasing and release tests |
| Parallel processing | `workloads.py`, `shared_engine.py`, `datasets/` |
| Benchmarking | `benchmark.py`, `dashboard.py`, `reports/` |
| Documentation | `README.md`, `docs/`, `demos/execution.gif` |
