# Project plan

**Problem.** After an earthquake people need a first number for the strength within minutes and a list of destroyed buildings within hours. Looking at thousands of roofs by hand takes days.

**Solution.** Two neural networks for the two questions, and a web app where people check the answers.

**Users.** Analysts who look at earthquakes and buildings, and an administrator who manages accounts.

## Functional requirements

1. Show recent real earthquakes and estimate the magnitude from original recordings.
2. Accept own recordings.
3. Compare each building before and after and show the result on a map.
4. Let people correct the network and export a list.

## Non-functional requirements

- Test with later years and with another city than in training.
- Work without paid services or map servers.
- Clear message when a recording or the data server is missing.
- Security: Argon2 password hashes, short access tokens, rotating refresh cookies, rate limits, audit log. Data of other users answers 404.

## Shape of the wave and numbers are separate inputs

Ground speed goes from 0.0000001 to 0.1 metres per second. A network cannot learn with such numbers. So the wave is
scaled to 1, and the size of the movement comes as logarithms in the seven features. The magnitude is a logarithm too.

## The model does not know the distance

A strong earthquake far away and a weak one nearby can shake a station equally. The network has to learn the distance
from the shape: far waves are longer and have lower frequencies. This makes the model useful with one station.

## A missed ruin is worse than a false alarm

A person checks the list anyway. So the alarm limit has the best F2 value instead of the best F1 value.

## A scan without a list of buildings

For a new city nobody has a list of buildings on the first day. So a window of 64 metres moves over the picture in steps of 22 metres, and the network compares both pictures in every window.
Two flights never show exactly the same place. ORB finds corners in both pictures and RANSAC keeps the movement on which most of them agree. If fewer than 25 agree, the app says that the
pictures do not show the same place.

## Several flights instead of one

More training pictures of the same ruins from other angles are worth more than artificial changes. In the test the answers of all flights are averaged.

## Split by time and by city

Pictures of the same street in training and test would make the result too good. So one complete city is the test.

## Same network for both pictures

With shared weights both pictures are described in the same way, and the difference has a meaning. The features of the
second picture are added, because rubble is visible even without the first one.

## No map server

Land outlines and satellite pictures are files of the app. It works without keys and does not send the address of the
user to a map company.

## Folder structure

```
backend/
  app/api/        Flask routes (magnitudes.py and damage.py are the main ones)
  app/ml/         magnitude.py and damage.py: prepare the input and ask the network
  app/services/   scedc.py (download), recordings.py (first wave, results), scan.py (whole area)
  app/data/       area, buildings and example recordings
  ml/             download, preparation and training
  ../demo/        Gradio demo
  app/api/        routes: check input and owner, call services
  app/db/         tables and database session
  app/core/       settings, security, errors, cache, logging
  alembic/        database migrations
  tests/
frontend/src/     pages, components, lib, test
frontend/e2e/     browser test
```
