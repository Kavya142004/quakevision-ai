# Publish to GitHub

To publish a copy in your own account, create an empty repository on GitHub first (no README, no license),
then run these commands inside the project folder.

```bash
git init -b main
```

```bash
git add .
```

Check that `.env` is **not** in the list before you commit:

```bash
git status --short | grep "\.env$" || echo "OK, no secrets"
```

```bash
git commit -m "Add QuakeVision AI"
```

```bash
git remote add origin https://github.com/YOUR-NAME/quakevision-ai.git
```

```bash
git push -u origin main
```

The workflow in `.github/workflows/ci.yml` then runs the linter, all tests and the build.

## Suggested commit order (if you prefer small commits)

1. `Add backend with accounts and database`
2. `Add main features and tests`
3. `Add machine learning model and training scripts`
4. `Add frontend`
5. `Add Docker, CI and documentation`

## Repository settings

- Description: Earthquake Magnitude and Satellite Based Disaster Damage Intelligence using Deep Learning
- Topics: `flask react typescript mysql tensorflow keras earthquake seismology satellite-imagery change-detection deep-learning gradio folium leaflet docker`
- Turn on **Secret scanning** and **Dependabot alerts** under Settings > Code security.

## Screenshots checklist

The pictures in `docs/screenshots/` were taken from the running application. Take them again when
the design changes:

- [x] `compare-dark.png`
- [x] `damage-map.png`
- [x] `dashboard.png`
- [x] `earthquakes.png`
- [x] `estimate.png`
- [x] `model.png`
- [x] `phone.png`
- [x] `scan.png`
- [x] `start.png`

