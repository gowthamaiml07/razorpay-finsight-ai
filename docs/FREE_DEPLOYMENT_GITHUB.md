# Free deployment github

The local workspace has no Git metadata. Run the scanner and check staging before the first commit. It reports paths and pattern categories without displaying candidate values. Review the allowlist and staged files manually because regex scanning is limited.

After source review and explicit repository creation authorization, the local preparation commands are

```powershell
backend/.venv/Scripts/python.exe scripts/scan_release_secrets.py
git init -b main
git add -- .gitignore .dockerignore .env.example AGENTS.md README.md Dockerfile Dockerfile.same-origin docker-compose.yml render.yaml package.json package-lock.json backend deploy docs frontend scripts tests data/evaluation
git diff --cached --name-only
git status --short
git commit -m "Prepare FinSight AI free deployment"
```

On GitHub Free, create an empty private repository. Add the remote with git remote add origin followed by the HTTPS URL. A later publication step is git push -u origin main. [GitHub Free plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)


After the private repository exists, set its exact URL in PowerShell and add it as the remote.

```powershell
$privateRepositoryUrl = 'https://github.com/YOUR-ACCOUNT/YOUR-PRIVATE-REPOSITORY.git'
git remote add origin $privateRepositoryUrl
# Run separately after publication is approved
git push -u origin main
```

