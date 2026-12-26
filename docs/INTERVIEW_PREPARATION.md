# Resume and interview preparation

Read the code before you use this. If you cannot explain a line below in your own words, look at
the file that is named next to it.

## Resume entry

**QuakeVision AI: Earthquake Magnitude and Satellite Based Disaster Damage Intelligence using Deep Learning** | Python, Flask, React, TypeScript, MySQL, TensorFlow/Keras, scikit-learn, OpenCV, ObsPy, Gradio, Folium, Docker

- Trained a 1D CNN in Keras on 15,538 real seismic recordings that estimates earthquake magnitude with an average error of 0.15 on 413 later earthquakes, compared with linear regression (0.26) and random forest (0.21) on engineered features.
- Built a siamese EfficientNetV2 on 22,733 satellite picture pairs of the 2023 Türkiye earthquake; averaging 4 satellite flights it finds 74% of the destroyed buildings in an unseen city (ROC AUC 0.90, version 1: 50% and 0.85), and it scans new areas after aligning both pictures with ORB and RANSAC.
- Developed a Flask, React and MySQL web app with live earthquake data, Leaflet damage map, human review and CSV export, plus a Gradio demo with Folium maps, covered by 78 automated tests.

## 60-second explanation

"QuakeVision answers two questions after an earthquake: how strong was it, and which buildings fell down? For the
first one I use original recordings from Southern California. A one-dimensional CNN sees 30 seconds of one station and
estimates the magnitude. It also gets seven features that I calculate. On earthquakes from 2023 on, the average error is 0.15. For the second one I use satellite
pictures from before and after the 2023 earthquake in Türkiye. The same EfficientNetV2 looks at both pictures of a building,
and a small head compares them. It learned from five places and was tested in another city, where it finds 74% of the
destroyed buildings, and 37% of its alarms are right. So the result is a list to check, not a decision. In the web app analysts see the map, correct the network and export a list. What I am careful
about: the labels come from volunteers, and strong earthquakes are rare in the data."

## Architecture in short

Magnitude: route in `magnitudes.py`, download in `scedc.py`, first wave and median in `recordings.py`, network in
`ml/magnitude.py`. Damage: list from MySQL, `ml/damage.py` only for own pictures, reviews change the map for everybody.

## 20 questions and answers

1. **What is magnitude?** A logarithmic measure of the size of an earthquake. One step more means ten times more ground movement and about 32 times more energy.
2. **Why does the CNN get two inputs?** The wave is scaled to values from -1 to 1, so the size of the movement would be lost. The seven features bring it back as logarithms (`prepare` in `ml/magnitude.py`).
3. **How do you know that the CNN is worth it?** I compared it with a constant answer (0.78), linear regression (0.26) and random forest (0.21). The CNN has 0.15 on the same test.
4. **Which features did you make for the simple models?** Largest movement, movement in the first 3 seconds, noise, time of the largest wave, duration, mean frequency and energy (`calculate_features`).
5. **What is STA/LTA?** The mean of a short window divided by the mean of a long window. When a wave arrives, the ratio jumps. I use 1 and 10 seconds and take the clearest jump. A filter removes slow movements before.
6. **How do you get metres per second from counts?** Every instrument has a sensitivity in its public description. Counts divided by this number are metres per second. It can change over time, so I check the date.
7. **Why the median of the stations?** One bad station cannot change it much.
8. **What is a siamese network?** The same network with the same weights looks at two inputs, and the results are compared.
9. **Why transfer learning?** A few thousand destroyed buildings are not enough to learn edges and textures from zero. EfficientNetV2 already knows them from ImageNet.
10. **How do you compare pictures of two flights?** ORB finds corners and describes them with bits. Equal corners in both pictures are pairs. Many pairs are wrong, so RANSAC tries many small samples and keeps the movement on which most pairs agree. Then I warp the second picture.
11. **Why average several flights?** The mistakes of single pictures come from shadows and angles, and they are different every time. The mean removes a part of them, like asking four people.
12. **Only about 6% of the buildings are destroyed. What did you do?** Every training batch has as many destroyed as standing buildings. I do not report accuracy first, because “all standing” would already be right in 94% of the cases. I use found buildings, right alarms, average precision and ROC AUC.
13. **How did you choose the limit?** With the best F2 value on the validation buildings, because a missed ruin is worse than a false alarm. In the test city this finds 74% of the ruins, but only 37% of the alarms are right.
14. **How good are your labels?** Volunteers marked destroyed buildings on the same kind of pictures. Missing marks are possible, so the share of right alarms is probably a little too low.
15. **How do you download 30 seconds out of a 50 MB file?** The file has records of 512 bytes sorted by station. I read single records with HTTP range requests and do a binary search (`scedc.py`).
16. **How does login work?** The server checks the Argon2 hash and returns a short access token (JWT) that stays in memory, plus a refresh token in an HttpOnly cookie. JavaScript cannot read that cookie, so an XSS bug cannot steal it (`api/auth.py`).
17. **What is refresh token rotation?** Every use returns a new refresh token, and the old one ends 30 seconds later. The 30 seconds are needed because a page can be reloaded before the new cookie arrives. Without them, a fast double reload signed the user out, which I found while testing.
18. **How do you stop a user from reading data of others?** Every query filters by owner. A foreign ID gives 404, not 403, so nobody learns that it exists. There are tests for this.
19. **Why MySQL and not MongoDB?** The data has clear relations and I need foreign keys, transactions and grouped queries.
20. **Where are the rate limits stored?** In memory, in `core/cache.py`. The app runs as one process with 8 threads, so that is enough. With more processes I would move them to Redis.

## Questions about devices

- **How does the app work on different devices?** One React app with responsive Tailwind classes. Phones get a bar at the bottom, tablets a menu button, laptops a fixed menu. `frontend/e2e/devices.spec.ts` opens every page in five sizes and fails when something is too wide.
- **What makes it installable?** A manifest with name and icons, and a service worker (`frontend/public/sw.js`) that keeps the files of the app. It never saves answers of the API, because they can hold personal data.
- **Why is there a Caddy container?** Browsers give the camera, the sensors and the service worker only to HTTPS or `localhost`. Caddy makes a certificate for the home network and passes the requests to the app.

## Challenges and solutions

| Challenge | Solution |
| --- | --- |
| One satellite flight has its own shadows and angles | All free flights over each city, one training pair for each, mean of the answers |
| Two uploaded pictures never fit exactly | ORB corners and RANSAC move the second picture onto the first one |
| The first CNN was not better than a random forest | Gave it the calculated features too and made small first waves more visible with a square root |
| The first download stopped near the end and everything was lost | Every request has three tries, and results are saved in parts so the script can continue |
| The finished network could not be exported for the app | The normalization inside of EfficientNet became an open input of the file. I replaced it with an equal layer, copied the weights and compared both networks: the difference is below 0.000001 |
| The first damage network called houses destroyed because the house next to them had collapsed | Only the middle of the picture reaches the last layers |
| It found only 8% of the ruins in the unseen city | More varied validation buildings and a limit that counts missed ruins more |
| The labels of a well-known research data set did not fit to the pictures | Took the original marks of the volunteers from the export of March 2023 |
| The satellite pictures of both dates have different light, angle and season | Random light and colour changes for each picture separately during training |
| Map servers cost money or need keys | Pictures and outlines are part of the app, shown with Leaflet image overlays |

## Possible improvements

- Add recordings from Japan and Italy to get more strong earthquakes.
- Read GeoTIFF files, so a scan gives coordinates.
- Radar pictures, because they work at night and through clouds.
