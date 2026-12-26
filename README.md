# QuakeVision AI: Earthquake Magnitude and Satellite Based Disaster Damage Intelligence using Deep Learning

After an earthquake two questions are urgent: how strong was it, and where are the destroyed buildings? QuakeVision
estimates the magnitude from recordings of the ground movement and compares satellite pictures from before and after
the earthquake. The result is a map that shows where help is needed first.

![Damage map](docs/screenshots/damage-map.png)

| Start page | Earthquake map | Estimate with recordings |
| --- | --- | --- |
| ![Start page](docs/screenshots/start.png) | ![Earthquake map](docs/screenshots/earthquakes.png) | ![Estimate with recordings](docs/screenshots/estimate.png) |

## Features

- **Live earthquakes:** the catalog of Southern California, up to yesterday, on a map. No API key.
- **Magnitude from the recording:** downloads the original data of up to five stations and compares the answer of the network with the official magnitude.
- **Own recordings:** upload miniSEED or SAC, the first wave is found automatically (STA/LTA).
- **Damage map of İslahiye (Türkiye, February 2023):** real satellite pictures before and after, one marker per building.
- **Scan of a new area:** upload two pictures of a place, for example from a drone. The app moves the second one onto the first one and marks the places where a building may have collapsed. No list of buildings is needed.
- **People have the last word:** analysts look at both pictures and correct the network. Every review is in the audit log.
- **Where to go first:** squares with the most alarms, and a CSV list for teams in the field.
- **Honest map:** it says how many of its alarms are right, and one click shows what the network missed and where it was wrong.
- **Gradio demo** with Folium maps for a quick look without account and database.
- Users, audit log, notifications, dark theme, layouts for phone, tablet, laptop and large screens. Installable as an app, with HTTPS in the home network and a QR code.

## Machine learning results

### Magnitude

Input: 30 seconds of vertical ground speed of one station, starting 5 seconds before the first wave. The model does not
get the distance to the earthquake. Data: 18,659 recordings of 4,183 real earthquakes (SCEDC, 2010 to 2025).

| Model | Average error, one station | Average error, all stations | At most 0.3 away, all stations |
| --- | --- | --- | --- |
| Always the same answer | 0.78 | 0.78 | 14% |
| Linear regression, 7 own features | 0.31 | 0.26 | 69% |
| Random forest, 7 own features | 0.27 | 0.21 | 80% |
| **1D CNN on the recording** | **0.20** | **0.15** | **88%** |

Split by time: training until 2020, validation 2021 and 2022, test from 2023 on (413 earthquakes). All stations of
one earthquake are always in the same part.

The CNN gets the recording **and** the seven features. A first version without them was not better than the random forest.

**Own files.** For an upload the app has to find the first wave itself. In 25 recordings of 60 seconds it was right to
0.2 seconds in 20 cases, too late in 3 and found nothing in 2.

**Limits:** strong earthquakes are rare. There are only 15 test recordings (3 earthquakes) from magnitude 5 on.
Very small earthquakes below magnitude 2 are estimated a little too strong (+0.14).

### Destroyed buildings

A siamese EfficientNetV2-B0: the same network looks at the picture before and the picture after. A small head gets the
features of the second picture and the difference of both. Every picture shows 64 x 64 metres, but only the middle
44 metres count, because the neighbours are visible too. The answer is the average of four turned pictures and of all satellite flights over the building.

| | Kahramanmaraş and west of Nurdağı (validation) | **İslahiye (test)** |
| --- | --- | --- |
| Buildings, destroyed | 1,302, 329 | 2,939, 171 |
| ROC AUC | 0.932 | 0.903 |
| Average precision | 0.85 | 0.61 |
| Destroyed buildings found | 91% | 74% |
| Right alarms | 63% | 37% |

The network learned with 22,733 pairs of pictures from five other places. The limit (0.461) was chosen with the validation buildings.

**Version 1 and version 2 on the same 2,939 buildings of the test city:**

| Version | Network and data | Found | Right alarms | Average precision | ROC AUC |
| --- | --- | --- | --- | --- | --- |
| 1 | MobileNetV2, one satellite flight, 11,006 training pairs | 50% | 44% | 0.50 | 0.848 |
| **2** | **EfficientNetV2-B0, 4 flights, 22,733 training pairs** | **74%** | **37%** | **0.61** | **0.903** |

Version 2 finds more ruins and gives more wrong alarms, because its limit is chosen in the same way (a missed ruin is worse). With an equally strict limit it is better in both: with 44% right alarms
it finds 63%, and with 50% found 65% of its alarms are right.

**Every flight alone:**

| Flight | Found | Right alarms | ROC AUC |
| --- | --- | --- | --- |
| 1040010082 | 83% | 23% | 0.895 |
| 1050050044 | 67% | 32% | 0.878 |
| 10300500D9 | 51% | 35% | 0.822 |
| 1040010083 | 74% | 28% | 0.894 |

**Scan of a whole area.** Without a list of buildings the answer is coarser and there is only one flight. In the example area from the test city it gives an alarm at 57% of the 21 marked ruins and at 13% of the 128 standing houses.

A satellite looks from another angle every time. High houses lean to another side and shadows are different, so a wrong answer is often wrong only once.
I looked at the test city after each version, so the result is a little optimistic. The decisions were made with the validation buildings.

**Limits:** the labels come from volunteers in OpenStreetMap. A building without a mark can be
damaged, so some "wrong" alarms are real. Cracks and a collapsed ground floor under a whole roof cannot be seen from
above. İslahiye has the same earthquake and the same satellite company as the training cities; another country can be
harder.

## Technology

| Part | Used |
| --- | --- |
| Frontend | React 19, TypeScript, Tailwind CSS, TanStack Query, Vite |
| Backend | Python 3.13, Flask, SQLAlchemy 2, Alembic, Pydantic |
| Database | MySQL 8.4 |
| Machine learning | TensorFlow and Keras (training), ONNX Runtime (prediction), scikit-learn, OpenCV, ObsPy |
| Moving pictures onto each other | OpenCV: ORB corners and RANSAC |
| Maps | Leaflet with our own pictures and outlines, no map server |
| Demo | Gradio and Folium |
| Testing | Pytest with a real MySQL, Vitest, Playwright |
| Delivery | Docker, Docker Compose, GitHub Actions |

## Architecture

```mermaid
flowchart LR
  B[React and Leaflet] --> A[Flask routes]
  A -->|catalog, recordings, instrument data| S[(SCEDC on AWS)]
  A --> R[First wave and unit conversion]
  R --> C[1D CNN: magnitude per station]
  C -->|median| A
  A -->|two pictures of an area| K[ORB and RANSAC: move, then windows of 64 m]
  K --> W[Siamese EfficientNetV2: before and after]
  A --> W
  A --> D[(MySQL)]
  T[ml/ training scripts] -->|ONNX files, building list| A
```

The recordings of one earthquake are often more than 50 MB. They are sorted by station, so the app finds a station with
a binary search and small range requests and downloads only about 30 seconds of it. The probabilities of the damage map
were calculated once during training and are loaded into the database at the first start.

## Database

```mermaid
erDiagram
  USERS ||--o{ ESTIMATES : makes
  USERS |o--o{ BUILDINGS : reviews
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ REFRESH_TOKENS : has
  USERS ||--o{ AUDIT_LOGS : causes
```

## Run it

### With Docker (easiest)

```bash
cp .env.example .env
```

Fill in `JWT_SECRET`, `MYSQL_PASSWORD` and `DEMO_PASSWORD` in `.env`, then:

```bash
docker compose up --build -d
```

```bash
docker compose exec app python -m app.cli seed
```

Open http://localhost:8000. Demo accounts: `analyst@example.com` and `admin@example.com`.

### On a phone, tablet or another computer

1. Connect both devices to the same Wi-Fi and open **Settings** in the app.
2. Type the IP address of the computer (Windows: `ipconfig`, Linux: `hostname -I`) and scan the QR code with the phone.
3. The phone opens `https://<IP address>:8407`. The first time it warns about the certificate, because the
   computer made it itself: choose "Advanced" and continue.

The layout changes with the screen: a bar at the bottom on phones, a menu button on tablets, a fixed menu on laptops.
"Add to Home Screen" puts the app on the phone. A real installation with an offline copy needs a trusted certificate,
so it works on `localhost` and after a deployment. A browser test opens every page in five sizes, from 360 to 1920 pixels.
If the phone finds no page, allow port 8407 in the firewall of the computer.

### Without Docker

You need Python 3.13, Node 22 and MySQL 8. Create a database called `quakevision-ai` and set
`DATABASE_URL` and `JWT_SECRET` in `.env`.

```bash
cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
```

```bash
alembic upgrade head && python -m app.cli seed && flask --app app.main run --port 8000 --debug
```

In a second terminal:

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5173.

### Environment variables

| Name | Needed | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | yes | MySQL address |
| `JWT_SECRET` | yes | At least 32 random characters |
| `ENVIRONMENT` | no | `production` turns on secure cookies (needs HTTPS) |
| `DEMO_PASSWORD` | no | Password for the demo accounts |

## Tests

```bash
cd backend && pytest
```

```bash
cd frontend && npm test
```

```bash
cd frontend && BASE_URL=http://localhost:8000 DEMO_PASSWORD=your-demo-password npm run e2e
```

`pytest` needs a MySQL server at `root:mysql@127.0.0.1:3306` (or set
`TEST_DATABASE_URL`). See [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md) for the last results.

## API

Main routes (all start with `/api/v1`):

| Method and path | What |
| --- | --- |
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Sessions |
| `GET /earthquakes?days=&smallest=` | Recent earthquakes of the catalog |
| `POST /magnitudes` | Download recordings of an earthquake and estimate |
| `POST /magnitudes/file` | Estimate for a miniSEED or SAC file |
| `GET /magnitudes`, `GET, DELETE /magnitudes/{id}` | Own estimates |
| `GET /area` | Buildings, limit and worst places |
| `PUT /buildings/{id}/review` | Decision of a person |
| `GET /area/report.csv` | List for the field teams |
| `POST /compare` | Two own pictures of a building, not saved |
| `POST /scan?width=` | Two own pictures of a whole area, not saved |
| `GET /dashboard`, `GET /model-card` | Totals and test results |
| `/admin/users`, `/admin/audit` | Administration |

## Train the model again

The trained models are in `backend/app/ml/artifacts`. To train again, install `tensorflow`, `tf2onnx`, `scikit-learn`,
`joblib`, `pandas`, `rasterio` and `pyproj`, and run in `backend/`:

```bash
python -m ml.download_quakes
```

```bash
python -m ml.train_magnitude
```

```bash
python -m ml.prepare_buildings <empty folder with 12 GB>
```

```bash
python -m ml.train_damage
```

`python -m ml.prepare_area <the same folder>` and `python -m ml.prepare_examples` make the map and the demo data.

### Gradio demo

```bash
pip install -r demo/requirements.txt
```

```bash
python demo/app.py
```

The Folium maps load their background from the OpenStreetMap server.

## Deploy and publish

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/GITHUB.md](docs/GITHUB.md). More about the
decisions is in [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md).

## License

MIT for the code. Satellite pictures: Maxar Open Data Program, CC BY-NC 4.0 (not for commercial use). Buildings:
OpenStreetMap contributors, ODbL, export of the Humanitarian OpenStreetMap Team. Recordings: SCEDC (2013),
doi:10.7909/C3WD3xH1. Outlines: Natural Earth and US Census. EfficientNetV2 start weights: Google, Apache 2.0.
