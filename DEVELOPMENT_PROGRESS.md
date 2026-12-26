# Development progress

| Phase | Status |
| --- | --- |
| 1 Planning and architecture | Done |
| 2 Frontend | Done |
| 3 Backend | Done |
| 4 Database | Done |
| 5 Machine learning | Done |
| 6 Security and performance | Done |
| 7 Testing | Done |
| 8 Docker | Done. Online deployment: **not done**, needs your hosting account |
| 9 Documentation | Done. Publishing: `docs/GITHUB.md` |
| 10 Resume and interview | Done |

## Last test run

| Tests | Result |
| --- | --- |
| Backend (Pytest, MySQL 8.4) | 55 passed |
| Frontend (Vitest) | 18 passed |
| Browser (Playwright, against the Docker container) | 5 passed |
| Docker image | builds, container is healthy, migrations and seed work |

## Version 2: weak points and what was done

| Weak point | Change | Result |
| --- | --- | --- |
| Many destroyed buildings missed, many wrong alarms | EfficientNetV2-B0, 22,733 instead of 11,006 training pairs, several satellite flights | same 2,939 test buildings: found 50% to 74%, right alarms 44% to 37%, average precision 0.50 to 0.61, ROC AUC 0.848 to 0.903. With as many right alarms as version 1 it finds 63% |
| The map worked only for one city with a list of buildings | Scan of two own pictures with ORB, RANSAC and moving windows | tests with moved, turned and scaled pictures |
| Only a website for a laptop | Layouts for phone, tablet and large screens, installable app, HTTPS in the home network with QR code | every page tested in five sizes |

## Known limits

- No password reset by email (needs a mail provider).
- Magnitudes were learned only from Southern California and HHZ instruments. Other regions and sensors can give wrong numbers.
- 26% of the destroyed buildings in the test city are missed, and 63% of the alarms are wrong.
- The scan of a whole area has no list of houses, so it also gives alarms at rubble places and building sites, and it was measured only with İslahiye. Pictures should show 0.3 to 0.6 metres per pixel.
- Too few strong earthquakes to trust the answer from about magnitude 5 on.
- The first wave of catalog earthquakes comes from the data center, so this is not an early warning system.
- Recordings appear some days after an earthquake.
- The damage map has one city. A new city needs new pictures and a run of the scripts.
- The network finds collapsed buildings, not cracks.
- The GitHub Actions workflow had not run on GitHub yet when this was written. The linter, the tests and the Docker build were run by hand.

## Next step

Publish to GitHub and deploy (see `docs/GITHUB.md` and `docs/DEPLOYMENT.md`).
