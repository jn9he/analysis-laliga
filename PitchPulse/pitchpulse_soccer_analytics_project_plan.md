# PitchPulse: A Free Soccer Analytics + Computer Vision Portfolio Project

> **Goal:** Build a replay-synchronized soccer analytics application that combines video-derived spatial tracking with open event and tracking data. The application displays a tactical pitch, pass maps, possession and play-by-play, expected goals (xG), replays, and an interpretable spatial model such as pitch control.

**Recommended primary stack:** Python, Streamlit, Pandas/NumPy, Plotly, mplsoccer, OpenCV, PyTorch/Ultralytics, ByteTrack, scikit-learn, DuckDB, Parquet, Git.

**Core positioning for a portfolio:** This is a **simulated-live / replay-synchronized analytics prototype**, not a production live-feed product. Recorded video is processed frame by frame and displayed as a live stream alongside synchronized event and spatial analytics.

---

## Table of Contents

1. [Project definition](#1-project-definition)
2. [Scope and feasibility](#2-scope-and-feasibility)
3. [Free data and tool plan](#3-free-data-and-tool-plan)
4. [System architecture](#4-system-architecture)
5. [Milestone 0: Set up the repository](#5-milestone-0-set-up-the-repository)
6. [Milestone 1: Event-data analytics MVP](#6-milestone-1-event-data-analytics-mvp)
7. [Milestone 2: Video and event synchronization](#7-milestone-2-video-and-event-synchronization)
8. [Milestone 3: Tracking and spatial-data pipeline](#8-milestone-3-tracking-and-spatial-data-pipeline)
9. [Milestone 4: Computer vision pipeline](#9-milestone-4-computer-vision-pipeline)
10. [Milestone 5: Spatial model](#10-milestone-5-spatial-model)
11. [Milestone 6: xG model](#11-milestone-6-xg-model)
12. [Milestone 7: Simulated live dashboard](#12-milestone-7-simulated-live-dashboard)
13. [Milestone 8: Validation and testing](#13-milestone-8-validation-and-testing)
14. [Milestone 9: Portfolio packaging](#14-milestone-9-portfolio-packaging)
15. [Data model and interfaces](#15-data-model-and-interfaces)
16. [Suggested project schedule](#16-suggested-project-schedule)
17. [Risks, limitations, and scope control](#17-risks-limitations-and-scope-control)
18. [Stretch goals](#18-stretch-goals)
19. [Definition of done](#19-definition-of-done)

---

# 1. Project Definition

## Product concept

**PitchPulse** is an interactive local web dashboard for a soccer match or selected match sequence. It synchronizes video with events and a tactical, top-down pitch view.

The dashboard should enable a viewer to:

- Watch a match replay or a 30–90 second sequence.
- View detected/tracked player and ball positions projected onto a standard soccer pitch.
- See live-updating possession, play-by-play, passes, shots, and cumulative xG.
- Click an event to jump to a matching replay window.
- Inspect a spatial model, such as pitch-control probabilities or team compactness.
- Compare known tracking data to video-derived tracking where reference labels are available.

<details>
<summary><strong>Project elevator pitch</strong></summary>

> PitchPulse converts soccer video and open match data into an explainable, replay-synchronized tactical analytics experience. It uses computer vision to detect and track match participants, maps them into pitch coordinates, combines those positions with event data, and renders live-updating pass, xG, and spatial-control visualizations.

</details>

<details>
<summary><strong>Key research questions</strong></summary>

- Can player and ball detections from a broadcast or single-camera view be projected reliably enough onto a top-down pitch for useful team-level analysis?
- How much additional explanatory value does a spatial model add beyond event-only pass and xG charts?
- Can event data stabilize or validate a computer-vision-derived match representation?
- Which calibration, tracking, and team-identification assumptions most affect spatial metric reliability?
- Can the application render video and analytics with sufficiently low delay to feel live during replay?

</details>

## Primary user story

> As an analyst watching a replay, I want to select a time or event and immediately see the match video, the tactical context on a pitch map, current team shape, the relevant pass/shot information, and the spatial value of the action.

## Success criteria

<details>
<summary><strong>Minimum viable success criteria</strong></summary>

- A user can select a match or clip in a local Streamlit application.
- The app displays a standard soccer pitch with event-based passes and shots.
- The app shows an event timeline and cumulative xG curve.
- Clicking a selected event seeks to a synchronized video timestamp or opens a short replay clip.
- The app calculates and displays at least one custom spatial metric.
- The repository includes reproducible setup instructions, data attribution, screenshots or a demo video, and documented limitations.

</details>

<details>
<summary><strong>Strong portfolio success criteria</strong></summary>

- Video-derived player detections and stable team-level tracks appear on a synchronized tactical pitch.
- A pitch-control map updates for a selected replay sequence.
- A pass is annotated with a spatial interpretation, for example: “This completed pass increased attacking pitch control by 0.14.”
- The project evaluates homography quality, xG calibration, and tracking or projection quality where labels are available.
- The README presents a concrete case study from a match sequence.

</details>

---

# 2. Scope and Feasibility

## Feature matrix

| Feature | Free and feasible? | MVP method | Notes |
|---|---:|---|---|
| Pass maps | Yes | Render event start/end locations | Start here |
| Pass networks | Yes | Aggregate completed passes by player pair | Event-driven |
| Play-by-play | Yes | Sort and filter event stream by match clock | Event-driven |
| Shot map and xG timeline | Yes | Use event data and provider xG | Fastest reliable version |
| Transparent custom xG | Yes | Logistic regression with shot geometry | Good statistics component |
| Clickable event replays | Yes | Match event time to local video time | Requires time alignment |
| Tracking-based team shape | Yes | Use Metrica sample tracking data | Validate before CV |
| Pitch control | Yes | Grid-based arrival-time model | Main spatial model |
| Player detection | Yes | Open-source detector on local video | Start team-level |
| Multi-object tracking | Yes | ByteTrack/DeepSORT | Tracking IDs are not names |
| Camera-to-pitch projection | Yes | Homography from visible field landmarks | Challenging but valuable |
| Video-only pass detection | Partly | Treat event data as source of truth first | Stretch goal |
| Accurate player names from video | Difficult | Jersey/OCR/re-identification later | Do not make MVP depend on it |
| Real-time pro-match feed | Not reliably free | Simulate live using replay | Rights and feed access are obstacles |

## Scope rule

**Do not start by inferring all match events from raw video.** Build a hybrid system:

1. Use event data as the authoritative event layer.
2. Use tracking data as a spatial ground truth / development baseline.
3. Use computer vision to reconstruct or enrich spatial context.
4. Fuse sources while explicitly showing confidence and limitations.

This delivers useful analytics early and prevents the entire project from being blocked by the hardest computer-vision tasks.

<details>
<summary><strong>Recommended first public release</strong></summary>

A Streamlit dashboard using StatsBomb event data and a Metrica sample match, featuring:

- Event-based passes, shot maps, xG, and play-by-play.
- Replay-synchronized event selection.
- A custom pitch-control or space-gained model using Metrica tracking data.
- Live-updating visualizations during playback.
- A CV prototype that detects/tracks players and projects team-level locations to a tactical pitch for a selected clip.

</details>

---

# 3. Free Data and Tool Plan

## Data sources

### StatsBomb Open Data

Use StatsBomb Open Data primarily for event analysis:

- Event JSON.
- Lineups.
- Competition, season, and match metadata.
- Selected 360-degree context files for some matches.
- Provider xG values in shot events where supplied.

Use cases:

- Pass maps and pass networks.
- Possession and play-by-play timelines.
- Shot map, cumulative xG, and custom event-based xG.
- Event-driven tactical case studies.

**Attribution requirement:** If publishing analysis based on this data, clearly identify StatsBomb as the data source and follow the repository’s attribution and media-pack instructions.

Repository: <https://github.com/hudl/open-data>

### Metrica Sports sample data

Use Metrica sample data to prototype tracking and event fusion:

- Sample tracking data.
- Event data.
- Two anonymized matches.

Use cases:

- Coordinate-system design.
- Pitch control.
- Team compactness and pressure measures.
- Validation of spatial metrics before video-derived reconstruction.

Repository: <https://github.com/metrica-sports/sample-data>

### SoccerNet Tracking

Use SoccerNet Tracking for video-oriented experiments and benchmarking. The tracking repository describes 12 complete single-camera games and 200 thirty-second clips with tracking annotations.

Use cases:

- Player/ball detection experiments.
- Multi-object tracking.
- Camera calibration.
- Comparison against provided tracking labels where licensing/access terms permit.

Repository: <https://github.com/SoccerNet/sn-tracking>

## Software tools

| Task | Preferred tools | Why |
|---|---|---|
| General analytics | Python, Pandas, NumPy, SciPy | Mature, free, easy to showcase |
| Soccer plotting | mplsoccer, Matplotlib, Plotly | Pitch drawings, pass maps, interactive charts |
| Event/tracking formats | Kloppy | Standardizes provider-specific formats and coordinate systems |
| CV video handling | OpenCV, FFmpeg | Frame extraction, overlays, video encoding |
| Detection | PyTorch + Ultralytics YOLO family | Accessible baseline object detection |
| Multi-object tracking | ByteTrack or DeepSORT | Persistent tracks over frames |
| ML modeling | scikit-learn | Transparent xG and baseline classifiers |
| App | Streamlit | Rapid interactive portfolio UI |
| Storage | Parquet + DuckDB | Fast local analysis without infrastructure |
| Testing | pytest | Coordinate and metric regression tests |
| Reproducibility | Git, uv/Poetry/conda, optional Docker | Professional project setup |

<details>
<summary><strong>Why Python is the recommended primary language</strong></summary>

Python gives you the shortest route to a complete analytical product because the event-data, computer-vision, spatial-statistics, and visualization ecosystems are mature and work together. You can still add a small C++ module later if you want to demonstrate optimization, such as a fast pitch-control-grid computation, but do not sacrifice completion speed for language complexity.

</details>

---

# 4. System Architecture

## High-level flow

```text
Open event data ─────┐
                     ├──> Data normalization ──> Event + tracking store ──┐
Tracking reference ──┘                                                     │
                                                                            ├──> Spatial analytics engine ──┐
Local match video ──> Frame reader ──> Detection ──> Tracking ──> Pitch projection ──┘                         │
                                                                                                                  ├──> Streamlit dashboard
Video/event clock mapping ────────────────────────────────────────────────────────────────────────────────────────┘
```

## Logical layers

| Layer | Input | Output | Main responsibility |
|---|---|---|---|
| Ingestion | JSON, CSV, video, metadata | Raw local files | Acquire and catalogue allowed data |
| Normalization | Raw events/tracking | Standardized tables | Align time, orientation, units, field dimensions |
| Vision | Video frames | Detections and tracks | Find players, referees, ball, and team groups |
| Calibration | Pitch landmarks + frames | Homography and confidence | Map image coordinates to pitch coordinates |
| Spatial engine | Player/ball positions | Control, pressure, shape metrics | Generate interpretable tactical context |
| Event engine | Events | Passes, shots, possessions, xG | Produce event-driven visual analytics |
| Synchronization | Event clock + video clock | Video seek mapping | Keep all panels aligned |
| Presentation | All computed states | Dashboard | Render interactive replay and analysis |

## Streaming/replay model

For the portfolio, do not require an external live feed. Process recorded video in time order and update dashboard state on each frame or small batch of frames.

```python
for frame_index, frame in enumerate(video_frames):
    video_seconds = frame_index / fps
    match_seconds = video_to_match_clock(video_seconds, alignment)
    active_events = events[events["match_seconds"] <= match_seconds]
    tracks = tracking_provider.get(frame_index)
    spatial_state = spatial_engine.update(tracks, active_events)
    render(frame, active_events, spatial_state)
```

The UI can feel live even though its source is a replay.

---

# 5. Milestone 0: Set Up the Repository

## Objective

Create a reproducible foundation before data/model work begins.

<details>
<summary><strong>Checklist</strong></summary>

- [ ] Create a GitHub repository, for example `pitchpulse-soccer-analytics`.
- [ ] Add a short README with the problem statement, system diagram, and initial roadmap.
- [ ] Add a license for your own code, such as MIT, after checking whether it fits your intended use.
- [ ] Add `.gitignore` entries for virtual environments, data, models, logs, and generated video.
- [ ] Choose one dependency manager: `uv`, Poetry, conda, or pip + requirements files.
- [ ] Create a reproducible environment file.
- [ ] Create a `data/README.md` describing data download/access steps rather than committing restricted raw data.
- [ ] Create `docs/data-attribution.md` for every third-party data source and its terms.
- [ ] Add a GitHub Issues or project board with milestones and acceptance criteria.
- [ ] Add a minimal `pytest` test suite and CI workflow if comfortable.

</details>

## Recommended structure

```text
pitchpulse/
├── app/
│   └── streamlit_app.py
├── data/
│   ├── raw/                 # ignored by Git
│   ├── processed/           # ignored or selectively versioned
│   ├── external/            # ignored by Git
│   └── README.md
├── docs/
│   ├── architecture.md
│   ├── data-attribution.md
│   ├── assumptions.md
│   └── case-study.md
├── notebooks/
│   ├── 01_event_eda.ipynb
│   ├── 02_xg_model.ipynb
│   └── 03_spatial_model.ipynb
├── src/
│   ├── ingestion/
│   ├── transforms/
│   ├── events/
│   ├── vision/
│   ├── calibration/
│   ├── spatial/
│   ├── models/
│   ├── visualization/
│   └── utils/
├── tests/
├── pyproject.toml
├── README.md
└── LICENSE
```

## Initial packages

```bash
uv init
uv add pandas numpy scipy scikit-learn plotly matplotlib mplsoccer streamlit duckdb pyarrow opencv-python ultralytics supervision pytest pyyaml
```

Notes:

- Install PyTorch using the official method appropriate to the machine and GPU/CPU.
- Add `kloppy` when beginning standardized event/tracking transformations.
- Keep the first environment small; add packages only when a milestone requires them.

<details>
<summary><strong>Milestone acceptance test</strong></summary>

Run a command that starts a blank Streamlit application, imports the project package, and runs at least one passing test. A new contributor should be able to understand the folder structure and know where to obtain data.

</details>

---

# 6. Milestone 1: Event-Data Analytics MVP

## Objective

Build useful soccer analytics before integrating computer vision. This produces a complete fallback portfolio artifact and a trusted event layer for later fusion.

## Required features

<details>
<summary><strong>Implementation checklist</strong></summary>

- [ ] Download/select one StatsBomb Open Data match.
- [ ] Load competition, season, match, lineup, and event data.
- [ ] Create a standardized event table.
- [ ] Normalize event locations to a clearly documented pitch convention.
- [ ] Build an interactive pitch plot.
- [ ] Render completed and incomplete passes.
- [ ] Render player pass maps.
- [ ] Aggregate passes into a pass network.
- [ ] Render shot locations.
- [ ] Build a cumulative xG-by-time chart.
- [ ] Create a filtered play-by-play table.
- [ ] Add filters for team, player, half, event type, and time range.
- [ ] Add a match summary: score, total shots, total xG, possessions, and pass completion.
- [ ] Save processed event tables to Parquet.

</details>

## Event table design

Use a normalized table instead of repeatedly reading nested JSON in UI code.

```text
event_id
match_id
period
match_seconds
team_id
team_name
player_id
player_name
event_type
outcome
possession_id
play_pattern
x_start
y_start
x_end
y_end
shot_xg
shot_outcome
body_part
is_set_piece
raw_json_path
```

## Coordinate conventions

Choose one canonical coordinate system. Recommended:

- Pitch size: 105 m long × 68 m wide.
- Origin: bottom-left of the attacking-normalized pitch, or center pitch—choose one and document it.
- All teams attack left-to-right after normalization.
- All raw-provider transformations occur once during ingestion.

Example conversion from a 120 × 80 coordinate system to meters:

```python
x_m = x_raw / 120.0 * 105.0
y_m = y_raw / 80.0 * 68.0
```

If an event belongs to the team attacking right-to-left in a half, flip it:

```python
x_norm = 105.0 - x_m
y_norm = 68.0 - y_m
```

Do not apply these conversions ad hoc inside visualizations. Centralize them in `src/transforms/coordinates.py`.

## Pass map logic

For each pass:

- Start: event location.
- End: pass end location.
- Color: team color or outcome color.
- Arrow opacity/width: optional use of pass length or model value.
- Completed passes: solid arrows.
- Incomplete passes: dashed/red arrows or muted arrows.

## Pass network logic

1. Keep completed passes for one team and a chosen time window.
2. Group by passer and recipient.
3. Count edges between player pairs.
4. Locate nodes using each player’s average pass-receipt/start location.
5. Set edge width proportional to pass count.
6. Set node size proportional to involvement, such as touches or passes attempted.

## xG display

Create two views:

- Shot map: marker size/color reflects provider xG.
- Cumulative xG: sum xG in chronological order, separately by team.

Do not describe provider xG as a score prediction. It is a probability estimate for individual shots; cumulative xG is the sum of those shot probabilities and is not necessarily the expected final score in a strict probabilistic sense.

<details>
<summary><strong>Milestone acceptance test</strong></summary>

A user can choose a team and a time interval, then see: (1) a pass map, (2) a pass network, (3) a shot/xG view, and (4) filtered event rows that agree with the selected match period.

</details>

---

# 7. Milestone 2: Video and Event Synchronization

## Objective

Connect events to replay footage so that the dashboard tells a coherent story rather than showing disconnected charts.

## Important constraint

Only process, display, or publish video you have permission to use under its terms. “Publicly viewable” footage is not automatically reusable. Keep unredistributable footage out of the repository, and publish code/instructions plus derived images or short permitted clips when necessary.

<details>
<summary><strong>Checklist</strong></summary>

- [ ] Choose a match/clip where video and events can be legally used together.
- [ ] Inspect video metadata: FPS, dimensions, duration, audio, keyframes.
- [ ] Define a mapping between video seconds and match-clock seconds.
- [ ] Store alignment configuration in a versioned YAML/JSON file.
- [ ] Support separate offsets for each half/period.
- [ ] Add a manual calibration UI or config fields for alignment correction.
- [ ] Implement event click → video seek/replay behavior.
- [ ] Implement time-slider → active-event highlighting behavior.
- [ ] Generate 8–12 second event-centered replay clips where useful.
- [ ] Display alignment confidence/status in the interface.

</details>

## Alignment configuration

```yaml
match_id: example_match
video_file: data/external/example_match.mp4
fps: 25.0
periods:
  - period: 1
    video_start_seconds: 4.73
    match_start_seconds: 0.0
  - period: 2
    video_start_seconds: 2789.20
    match_start_seconds: 2700.0
```

## Mapping functions

For a selected period:

\[
\text{match seconds} = \text{video seconds} - \text{video start offset} + \text{period match start}
\]

\[
\text{video seconds} = \text{match seconds} - \text{period match start} + \text{video start offset}
\]

## Recommended synchronization workflow

1. Find a visually clear event such as kickoff, a goal, or a corner.
2. Record the time in the event feed and video player.
3. Calculate an initial offset.
4. Validate against at least 5 events across the period.
5. Record the median timing error.
6. Use a separate offset per half if the video contains halftime interruptions, edits, or different clock behavior.

## Replay behavior

When an event is selected at match time \(t\):

- Start replay at \(t - 6\) seconds.
- End replay at \(t + 4\) seconds.
- Highlight the selected event in the timeline.
- Update pitch overlays to the replay time.
- Optionally freeze the pitch-control map at the event frame and show “before / after” state.

<details>
<summary><strong>Milestone acceptance test</strong></summary>

Clicking a pass or shot in the event table consistently opens/positions video within a documented target error, for example ±1 second. Validate this against a small set of manually inspected events.

</details>

---

# 8. Milestone 3: Tracking and Spatial-Data Pipeline

## Objective

Implement the spatial foundation using known tracking data before depending on computer vision. Metrica sample data is the recommended development source.

## Canonical tracking schema

```text
match_id
period
frame_id
match_seconds
entity_id
entity_name             # optional; may be null
team_id
team_name
entity_type             # player, goalkeeper, referee, ball
x_m
y_m
z_m                     # optional, especially ball height
vx_mps                  # optional/derived
vy_mps                  # optional/derived
speed_mps               # optional/derived
confidence              # 1.0 for trusted source if appropriate
source                  # reference_tracking, cv_tracking, fused
```

## Implementation checklist

<details>
<summary><strong>Tracking processing checklist</strong></summary>

- [ ] Load the sample tracking format.
- [ ] Identify home, away, goalkeeper, ball, and missing-value conventions.
- [ ] Convert tracking positions to the canonical 105 × 68 m pitch.
- [ ] Normalize attacking direction by half.
- [ ] Align tracking frames to event time.
- [ ] Reshape wide tracking data to a long entity-by-frame table.
- [ ] Compute velocities using finite differences.
- [ ] Smooth velocities/positions to reduce noise.
- [ ] Flag unrealistic speeds and missing tracks.
- [ ] Persist processed tracking as partitioned Parquet.
- [ ] Write tests for pitch boundaries, direction flips, and frame/time conversion.

</details>

## Velocity estimation

For positions sampled at time step \(\Delta t\):

\[
v_x(t) = \frac{x(t + \Delta t) - x(t - \Delta t)}{2\Delta t}
\]

\[
v_y(t) = \frac{y(t + \Delta t) - y(t - \Delta t)}{2\Delta t}
\]

\[
\text{speed}(t) = \sqrt{v_x(t)^2 + v_y(t)^2}
\]

Use smoothing before or after differentiation. A rolling median, Savitzky–Golay filter, or a simple Kalman filter are reasonable options. Report which method you used.

## Team-shape metrics

Implement simple, interpretable metrics before complex models:

- **Team centroid:** mean player \(x,y\) position.
- **Team width:** maximum minus minimum player \(y\) position.
- **Team length:** maximum minus minimum player \(x\) position.
- **Team spread:** average player distance to team centroid.
- **Defensive line height:** a robust summary such as the median/quantile position of defenders after accounting for direction.
- **Nearest defender distance:** distance from ball carrier to nearest opponent.
- **Ball progression:** movement toward the opponent goal over a possession.

<details>
<summary><strong>Milestone acceptance test</strong></summary>

For a selected 30-second sequence, the dashboard can animate reference player and ball locations on a tactical pitch and show at least three changing team-shape metrics with correct units and directions.

</details>

---

# 9. Milestone 4: Computer Vision Pipeline

## Objective

Extract team-level player and ball positions from video, then map them onto the tactical pitch. This is the most technically challenging phase, so keep outputs inspectable and confidence-aware.

## CV pipeline

```text
Video frame
  ↓
Object detection: player / goalkeeper / referee / ball
  ↓
Multi-object tracking: persistent track IDs
  ↓
Team classification: jersey-color grouping
  ↓
Pitch landmark detection or manual annotation
  ↓
Homography estimation
  ↓
Bottom-center player points projected into pitch coordinates
  ↓
Smoothing, validation, and storage
```

## Stage A: Video ingestion

<details>
<summary><strong>Checklist</strong></summary>

- [ ] Use OpenCV/FFmpeg to inspect FPS, resolution, and duration.
- [ ] Extract a short, representative clip first.
- [ ] Create a frame sampler and frame cache.
- [ ] Store frame number, video seconds, match seconds, and source file path.
- [ ] Build a debug video with frame index and timestamp burned in.
- [ ] Decide whether processing will run at full FPS or a lower analysis FPS.

</details>

## Stage B: Object detection

Initial target classes:

- Player.
- Goalkeeper if distinguishable.
- Referee, optional but useful to exclude.
- Ball.

<details>
<summary><strong>Checklist</strong></summary>

- [ ] Run a pretrained detector on 50–100 sampled frames.
- [ ] Draw detection boxes and confidence values.
- [ ] Measure obvious failure modes: distant players, goalkeeper, crowd, sideline staff, ball blur.
- [ ] Set class-specific confidence thresholds where needed.
- [ ] Keep raw detections before tracking for debugging.
- [ ] Export an annotated sample MP4 or GIF for README evidence.

</details>

**Practical note:** The ball is much smaller and harder to detect than players. Treat ball tracking as a separate component with lower initial expectations. A useful first visualization can be player-only, combined with event-derived ball location.

## Stage C: Multi-object tracking

Use ByteTrack or DeepSORT to associate detections over time.

<details>
<summary><strong>Checklist</strong></summary>

- [ ] Assign a persistent `track_id` to player detections.
- [ ] Track detection age, lost frames, and confidence.
- [ ] Visualize trajectory trails over a short clip.
- [ ] Filter tracks that are too short or appear outside expected field regions.
- [ ] Compare tracked count with expected on-field player counts.
- [ ] Avoid equating `track_id` with a real player identity.

</details>

## Stage D: Team classification

Start with team-level classification, not player names.

Suggested approach:

1. Crop an upper-body region from each player bounding box.
2. Convert crop pixels to HSV or Lab color space.
3. Extract dominant colors while excluding grass-like colors.
4. Cluster player appearance vectors into two team clusters, with optional goalkeeper/referee clusters.
5. Smooth class labels across each track.
6. Manually inspect and correct a small clip if needed.

<details>
<summary><strong>Checklist</strong></summary>

- [ ] Build upper-body crop extraction.
- [ ] Remove grass/background pixels using color thresholds or masks.
- [ ] Generate one color feature vector per detection or track.
- [ ] Cluster into home, away, and optional official/goalkeeper groups.
- [ ] Apply temporal smoothing per `track_id`.
- [ ] Calculate a simple classification confidence.
- [ ] Build a debug overlay that colors bounding boxes by inferred team.

</details>

## Stage E: Camera calibration and homography

### Concept

A homography maps points from the image plane to the pitch plane. Use visible, known field landmarks such as corners, penalty-box corners, center-circle intersections, goal-area corners, and touchline intersections.

For a point in the video image \(p_{image}\), calculate its top-down location:

\[
p_{pitch} \sim H p_{image}
\]

where \(H\) is a 3×3 homography matrix and \(\sim\) denotes equality up to a scale factor.

### Critical implementation choice

Project the **bottom center** of a player bounding box—not the box center—because it more closely approximates the player’s foot contact with the ground plane.

```python
foot_x = (x1 + x2) / 2
foot_y = y2
```

### Recommended progression

1. Start with manually annotated field landmarks for one camera shot/clip.
2. Compute homography with `cv2.findHomography` and RANSAC.
3. Overlay transformed player positions on a pitch.
4. Build a calibration debug screen.
5. Later experiment with automatic pitch-line/keypoint detection.
6. Re-estimate calibration when the broadcast camera changes, zooms heavily, or cuts to a replay.

<details>
<summary><strong>Checklist</strong></summary>

- [ ] Define canonical pitch landmark coordinates in meters.
- [ ] Build a manual landmark annotation tool or config format.
- [ ] Capture at least four non-collinear image/pitch correspondences.
- [ ] Use RANSAC homography estimation.
- [ ] Store homography by camera segment/frame range.
- [ ] Project reference landmarks back into image space to inspect error.
- [ ] Calculate and display reprojection error.
- [ ] Reject/flag low-quality calibrations.
- [ ] Recalibrate after meaningful camera changes.
- [ ] Transform player foot points to pitch coordinates.
- [ ] Clip or flag impossible pitch positions.

</details>

### Reprojection error

For known corresponding pitch landmarks \(x_i\) and their estimated values \(\hat{x}_i\):

\[
\text{RMSE} = \sqrt{\frac{1}{n}\sum_{i=1}^{n}\|x_i - \hat{x}_i\|^2}
\]

Report this metric by camera segment. It makes the CV component measurable rather than purely visual.

## CV output schema

```text
match_id
period
frame_id
video_seconds
match_seconds
track_id
team_label
object_class
bbox_x1
bbox_y1
bbox_x2
bbox_y2
detection_confidence
tracking_confidence
calibration_id
x_m
y_m
projection_confidence
```

<details>
<summary><strong>Milestone acceptance test</strong></summary>

For a chosen 15–30 second clip, produce a debug video with detections, tracks, team labels, and a side-by-side tactical pitch showing projected team-level positions. Also report homography reprojection error and known limitations for the clip.

</details>

---

# 10. Milestone 5: Spatial Model

## Objective

Build one clear spatial model that converts player locations into tactical context. The recommended primary model is **pitch control**.

## Pitch-control model

### Intuition

Divide the pitch into a grid. For every cell, estimate which team can reach/control that space first based on the position and effective movement speed of nearby players.

### Simple time-to-arrival model

For player \(i\) at position \(p_i\) and grid cell \(g\):

\[
T_i(g) = \frac{\|p_i - g\|}{v_i^{effective}}
\]

Start with a fixed effective speed, such as a documented value chosen for a prototype. Later, use smoothed observed player velocity, acceleration limits, direction change, and reaction time.

### Team-control probability

For each cell, calculate a soft contribution from each player and then compare team totals:

\[
P(\text{home controls } g) =
\frac{\sum_{i \in home} e^{-\lambda T_i(g)}}
{\sum_{i \in home} e^{-\lambda T_i(g)} + \sum_{j \in away} e^{-\lambda T_j(g)}}
\]

Where \(\lambda\) controls how strongly time advantage converts into a probability-like score.

This is a descriptive model estimate, not a direct observed probability. State its assumptions clearly in the UI and documentation.

## Implementation plan

<details>
<summary><strong>Pitch-control checklist</strong></summary>

- [ ] Define pitch grid resolution, for example 52 × 34 cells.
- [ ] Verify all player positions lie in canonical pitch coordinates.
- [ ] Exclude invalid/missing positions.
- [ ] Start with a constant player effective speed.
- [ ] Calculate each player’s arrival-time surface over the grid.
- [ ] Aggregate player influence by team.
- [ ] Convert team influence to control score/probability.
- [ ] Render control as a translucent heatmap under player locations.
- [ ] Add an animation or a selected-frame view.
- [ ] Profile performance and cache results for the chosen frame rate.
- [ ] Record all assumptions in `docs/assumptions.md`.

</details>

## Suggested initial parameters

| Parameter | Initial value | Why it is only a starting point |
|---|---:|---|
| Pitch grid | 52 × 34 | About one cell every 2 m; visually useful and computationally manageable |
| Effective player speed | 5–7 m/s | Simplified reachability assumption; tune/validate rather than claim realism |
| Influence sharpness \(\lambda\) | Tune empirically | Controls how sharply arrival-time differences separate teams |
| Update interval | 5–10 frames initially | Reduces compute while retaining visible movement |
| Position smoothing window | 3–7 frames initially | Suppresses tracker jitter; validate against loss of responsiveness |

## Pass-space model

For a pass from start location \(s\) to end location \(e\), calculate the change in attacking pitch control:

\[
\Delta PC = PC_{attack}(e) - PC_{attack}(s)
\]

Create a transparent derived score:

\[
\text{Space Gained} = \Delta PC \times \text{progression factor} \times \mathbb{1}(\text{completed pass})
\]

Possible progression factor:

\[
\text{progression factor} = \max\left(0, \frac{x_e - x_s}{105}\right)
\]

This produces a portfolio-original, explainable metric. Label it **Space Gained** or **Pitch Control Added**, not expected threat, unless you develop and validate a true expected-threat framework.

## Supporting spatial metrics

<details>
<summary><strong>Implement at least two supporting metrics</strong></summary>

- [ ] Team compactness: average player distance from team centroid.
- [ ] Team width and length.
- [ ] Defensive line height.
- [ ] Ball-carrier nearest-defender distance.
- [ ] Number of opponents within 3 m / 5 m of ball carrier.
- [ ] Available forward passing lanes using control along the pass path.
- [ ] Final-third or penalty-area control percentage.

</details>

## Example case study

Choose one completed forward pass and show:

1. Video replay before the pass.
2. Player positions and pitch-control map at pass initiation.
3. Pass start/end location and nearest-defender distances.
4. Pitch-control difference between origin and destination.
5. Video replay after reception.
6. A short interpretation, with uncertainty statement.

Example language:

> The pass moved possession into a region with higher attacking control and more forward territory. This is a model-based estimate derived from player positions and arrival-time assumptions; it does not establish that the pass caused a scoring chance.

<details>
<summary><strong>Milestone acceptance test</strong></summary>

A selected frame displays a pitch-control map, both teams’ positions, and a legend. A selected pass displays a calculated Space Gained value and a reproducible explanation of its inputs.

</details>

---

# 11. Milestone 6: xG Model

## Objective

Show provider xG for a polished baseline and build a transparent personal xG model to demonstrate statistical modeling and evaluation.

## Stage A: Provider xG

Display provider-supplied xG from StatsBomb shot events when present.

<details>
<summary><strong>Provider xG checklist</strong></summary>

- [ ] Identify the shot xG field in the standardized event table.
- [ ] Plot shots with marker size/color based on xG.
- [ ] Build chronological cumulative xG by team.
- [ ] Add shot tooltips: player, minute, outcome, body part, xG.
- [ ] Clearly label the figure as provider xG.

</details>

## Stage B: Custom xG model

### Baseline logistic regression

Train a logistic regression predicting whether a shot resulted in a goal:

\[
P(\text{goal}) = \sigma(
\beta_0 + \beta_1 \cdot \text{distance}
+ \beta_2 \cdot \text{angle}
+ \beta_3 \cdot \text{body part}
+ \beta_4 \cdot \text{play type}
)
\]

Where \(\sigma\) is the logistic function.

### Shot geometry

Assume the center of the target goal is \((105, 34)\) on the normalized attacking pitch.

Distance:

\[
\text{distance} = \sqrt{(105 - x)^2 + (34-y)^2}
\]

A practical angle feature can be calculated relative to goal-post coordinates. Use a stable numerical implementation and explain the convention in your notebook.

### Suggested features

| Feature | Priority | Notes |
|---|---:|---|
| Distance to goal | Required | Strong, interpretable baseline feature |
| Shot angle | Required | Captures central versus wide locations |
| Header versus foot | Recommended | Often materially changes conversion |
| Open play versus set piece | Recommended | Interpretable game-context feature |
| Penalty flag | Required if included | Penalties should be modeled separately or clearly flagged |
| First-time shot | Optional | Use only if consistently available |
| Goalkeeper/defender proximity | Advanced | Requires 360 or tracking, more missingness/complexity |
| Assist/pass type | Advanced | Useful but requires careful leakage review |

## Data split strategy

Avoid randomly splitting individual shots if that causes strong match/team leakage. Prefer one of:

- Train on earlier competitions/seasons and test on held-out competition/season.
- Group split by match.
- Group split by competition, if adequate data exists.

## Evaluation checklist

<details>
<summary><strong>xG validation checklist</strong></summary>

- [ ] Define the target: goal = 1, non-goal shot = 0.
- [ ] Remove or separately model penalty kicks.
- [ ] Create train/validation/test or cross-validation grouped by match.
- [ ] Fit a logistic-regression baseline.
- [ ] Report Brier score.
- [ ] Report log loss.
- [ ] Report ROC-AUC as a secondary discrimination metric.
- [ ] Plot calibration curve.
- [ ] Inspect coefficient signs and plausibility.
- [ ] Compare predicted and observed conversion by xG bins.
- [ ] Save model version, feature list, and preprocessing metadata.
- [ ] State that provider xG and custom xG use different methods/features and are not directly interchangeable.

</details>

## What to emphasize in the portfolio

A transparent, calibrated logistic-regression xG model is more impressive than an opaque complex model with weak validation. Explain:

- Feature definitions.
- Handling of penalties and unusual shot types.
- Train/test split logic.
- Calibration results.
- Limitations from open-data sample coverage.

<details>
<summary><strong>Milestone acceptance test</strong></summary>

The repository contains a reproducible notebook or script that trains xG, reports calibration/Brier score/log loss, saves the model, and makes it available to the dashboard for selected shots.

</details>

---

# 12. Milestone 7: Simulated Live Dashboard

## Objective

Integrate all usable components into an interactive product that looks and behaves like a live analysis workstation during replay.

## Recommended layout

```text
┌─────────────────────────────┬──────────────────────────────┐
│ Video replay                │ Tactical pitch               │
│ Detection/tracking overlay  │ Players, ball, pitch control │
├─────────────────────────────┼──────────────────────────────┤
│ Play-by-play and filters    │ xG timeline / pass network   │
├─────────────────────────────┴──────────────────────────────┤
│ Selected event explanation, model assumptions, confidence   │
└────────────────────────────────────────────────────────────┘
```

## Dashboard controls

<details>
<summary><strong>Required controls</strong></summary>

- [ ] Match selector.
- [ ] Team selector.
- [ ] Period/half selector.
- [ ] Match-time slider.
- [ ] Play/pause control.
- [ ] Playback speed selector.
- [ ] Event-type filters.
- [ ] Player filter when event data supports it.
- [ ] Toggle for event layer, CV layer, tracking layer, and pitch-control layer.
- [ ] Toggle for provider xG versus custom xG.
- [ ] Selected-event replay action.
- [ ] “Model assumptions” panel.
- [ ] “Data/source” panel.

</details>

## Frame update policy

Avoid recomputing every expensive model at full video FPS initially.

Suggested policy:

- Render video at a useful rate for the UI.
- Update pitch control every 5–10 frames, then interpolate or hold between updates.
- Precompute metrics for a selected clip where possible.
- Store frame-level outputs in Parquet or efficient arrays.
- Cache read-heavy results in Streamlit.

## Interface confidence signals

Show when a visual is based on different data sources:

| Component | Recommended label |
|---|---|
| Event pass/shot | “Event data” |
| Player positions from Metrica | “Reference tracking” |
| Player positions from video | “CV projection” |
| Fusion result | “Fused estimate” |
| Poor homography frame | “Low calibration confidence” |
| Missing ball track | “Ball location unavailable / event-derived” |

This makes the project more credible and demonstrates responsible modeling.

<details>
<summary><strong>Milestone acceptance test</strong></summary>

A user can press play on a clip and see the video, active event, tactical pitch, and at least one updating analytic view remain synchronized. Selecting an event updates all relevant panels and opens the correct replay region.

</details>

---

# 13. Milestone 8: Validation and Testing

## Objective

Make the project a data-science and engineering portfolio piece, not just a visualization demo.

## Validation plan

| Component | Metric | How to evaluate |
|---|---|---|
| Event normalization | Unit-test coordinate transforms | Known raw points map to expected canonical coordinates |
| Event/video sync | Timing error in seconds | Compare selected events to visible video actions |
| Homography | Landmark reprojection RMSE | Use held-out or manually labeled field landmarks |
| Player tracking | Track continuity / labeled benchmark metrics where available | Evaluate against SoccerNet/known labels if permitted |
| Team classification | Accuracy on manually labeled frames | Sample frames/tracks and label team class |
| CV-to-reference projection | Mean position error in meters | Compare projected CV tracks to reference tracking after alignment |
| xG | Brier score, log loss, calibration curve | Held-out/grouped-match test data |
| Pitch control | Sensitivity analysis | Vary grid size, speed, and lambda; inspect stability |
| Dashboard | Manual end-to-end checks | Verify selection/time synchronization and source labels |

## Testing checklist

<details>
<summary><strong>Automated tests</strong></summary>

- [ ] Coordinate conversions preserve pitch boundaries.
- [ ] Direction flip twice returns original coordinates.
- [ ] Event time converts correctly to video time for every period.
- [ ] Pass map uses start/end coordinates from the same event.
- [ ] Cumulative xG is non-decreasing by team.
- [ ] Spatial grid values have valid dimensions and finite values.
- [ ] Pitch-control values stay in \([0,1]\) or documented score range.
- [ ] Invalid player coordinates are excluded/flagged.
- [ ] Homography rejects insufficient/non-valid landmark configurations.
- [ ] Processed data schemas validate expected columns and types.

</details>

<details>
<summary><strong>Manual QA checklist</strong></summary>

- [ ] Check at least 10 event-to-video alignments.
- [ ] Check multiple camera angles/segments for projection behavior.
- [ ] Review player detections near touchlines and crowded areas.
- [ ] Review ball detection around passes/shots.
- [ ] Inspect direction normalization in both halves.
- [ ] Check that team colors remain understandable for color-blind users.
- [ ] Verify every displayed metric has units or a clear definition.
- [ ] Verify all third-party data and media are attributed.

</details>

## Assumption and uncertainty policy

Document every important model assumption. Examples:

- The pitch is approximated as a plane for homography projection.
- Player foot location is approximated by bounding-box bottom center.
- Effective movement speed is simplified in the early pitch-control model.
- Video-derived positions are estimates affected by calibration, occlusion, and camera motion.
- Event data is authoritative for pass/shot labels in the MVP.
- Spatial-control values are model outputs, not direct measurements of player intent.

---

# 14. Milestone 9: Portfolio Packaging

## Objective

Turn the technical work into a compelling, understandable public portfolio project.

## README checklist

<details>
<summary><strong>README sections</strong></summary>

- [ ] One-sentence project summary.
- [ ] Demo GIF/screenshot or short embedded demo link where permitted.
- [ ] Feature list.
- [ ] Architecture diagram.
- [ ] Data sources and attribution.
- [ ] Installation instructions.
- [ ] How to obtain data locally.
- [ ] How to run the dashboard.
- [ ] Model descriptions: xG, pitch control, projection.
- [ ] Evaluation results.
- [ ] Limitations and future work.
- [ ] Project structure.
- [ ] Reproducibility instructions.
- [ ] Acknowledgements for open-source libraries and datasets.

</details>

## Demo video outline

Target 3–5 minutes.

1. State the problem: soccer analysis needs event context plus spatial context.
2. Show the dashboard’s event-only baseline.
3. Select a shot and demonstrate xG/replay synchronization.
4. Select a pass and show the pass map/network.
5. Play a 15–30 second sequence with tactical pitch and pitch-control updates.
6. Show CV detections and top-down projection side by side.
7. Explain evaluation metrics and limitations.
8. Finish with future extensions.

## Case-study document

Write one concise match-sequence case study:

- Context: teams, score state, match minute, and possession.
- Trigger: an important completed pass, turnover, or shot.
- Evidence: video frame, event record, tactical pitch, and pitch-control map.
- Quantification: xG, pass length, Space Gained, pressure/compactness.
- Interpretation: what changed tactically.
- Uncertainty: data source and model limitations.

## Resume bullet examples

- Built a replay-synchronized soccer analytics platform in Python that fused open event/tracking data with computer-vision player tracks to render live tactical pitch maps, pass networks, xG timelines, and interactive video replays.
- Developed and evaluated a grid-based pitch-control model and an interpretable logistic-regression xG model, reporting calibration and prediction-quality metrics on held-out match data.
- Implemented broadcast-video player detection, multi-object tracking, and homography-based pitch projection with quantitative calibration error reporting.

---

# 15. Data Model and Interfaces

## Canonical coordinate standard

Use a single pitch standard throughout analytical code:

```text
Pitch length: 105 meters
Pitch width: 68 meters
Orientation: attacking direction normalized left-to-right
Units: meters
Time: seconds from match start plus explicit period
```

## Important modules

```text
src/
├── ingestion/
│   ├── statsbomb.py
│   ├── metrica.py
│   └── video.py
├── transforms/
│   ├── coordinates.py
│   ├── orientation.py
│   └── time_alignment.py
├── events/
│   ├── passes.py
│   ├── shots.py
│   ├── possessions.py
│   └── timeline.py
├── vision/
│   ├── detector.py
│   ├── tracker.py
│   ├── team_classifier.py
│   └── overlays.py
├── calibration/
│   ├── landmarks.py
│   ├── homography.py
│   └── quality.py
├── spatial/
│   ├── pitch_control.py
│   ├── compactness.py
│   ├── pressure.py
│   └── pass_value.py
├── models/
│   ├── xg_features.py
│   ├── xg_train.py
│   └── xg_evaluate.py
└── visualization/
    ├── pitch.py
    ├── replay.py
    ├── timeline.py
    └── dashboard_components.py
```

## Function-interface sketches

```python
def normalize_event_coordinates(events: pd.DataFrame) -> pd.DataFrame:
    """Return events in canonical 105x68-meter attacking-normalized coordinates."""


def event_to_video_seconds(match_seconds: float, period: int, alignment: dict) -> float:
    """Map match clock to local video seconds."""


def estimate_homography(image_points: np.ndarray, pitch_points: np.ndarray) -> tuple[np.ndarray, float]:
    """Return homography and landmark reprojection RMSE."""


def project_detection_foot_to_pitch(bbox: np.ndarray, homography: np.ndarray) -> tuple[float, float]:
    """Project the bottom-center of a detection box to pitch coordinates."""


def calculate_pitch_control(players: pd.DataFrame, grid: np.ndarray, params: dict) -> np.ndarray:
    """Return home-team control score for each pitch-grid cell."""


def calculate_space_gained(pass_event: pd.Series, control_map: np.ndarray) -> float:
    """Calculate documented custom spatial pass value."""


def make_xg_features(shots: pd.DataFrame) -> pd.DataFrame:
    """Return a reproducible feature matrix for custom xG training."""
```

---

# 16. Suggested Project Schedule

## Twelve-week plan

| Week | Main focus | Concrete output |
|---|---|---|
| 1 | Repository, data plan, architecture | Repository, README, environment, data attribution file |
| 2 | Event ingestion and normalization | Standardized event Parquet table |
| 3 | Event visualizations | Pass map, pass network, shot map, xG timeline |
| 4 | Dashboard baseline | Streamlit event analytics app |
| 5 | Video/event synchronization | Event click → replay jump |
| 6 | Reference tracking ingestion | Animated tactical pitch from Metrica data |
| 7 | Team-shape analytics | Compactness, line height, pressure metrics |
| 8 | Pitch-control model | Grid heatmap and Space Gained prototype |
| 9 | Detection and tracking | Annotated video with stable tracks |
| 10 | Homography/projection | Side-by-side video and projected tactical pitch |
| 11 | Custom xG and validation | Trained model, calibration report, quality metrics |
| 12 | Integration and presentation | Case study, demo video, polished README |

## If time is limited: six-week version

1. Week 1: Repo, StatsBomb ingestion, canonical event table.
2. Week 2: Pass map/network, shots, xG, play-by-play.
3. Week 3: Streamlit dashboard and replay synchronization.
4. Week 4: Metrica tracking data and team-shape metrics.
5. Week 5: Pitch control plus Space Gained case study.
6. Week 6: Polish, tests, documented limitations, demo video.

In the six-week version, describe CV as a clearly separated prototype or future phase. Do not lower the quality of the completed event/spatial application to chase video-only inference.

---

# 17. Risks, Limitations, and Scope Control

## Known technical risks

| Risk | Why it happens | Mitigation |
|---|---|---|
| Camera calibration fails | Broadcast pans, zooms, cuts, hides field lines | Calibrate by camera segment; start with static/single-camera clips; show confidence |
| Ball detection is unreliable | Ball is small, blurred, occluded | Treat separately; fuse event location; do player-only visualization first |
| Track IDs switch | Occlusion/crowding and detector misses | Use tracker tuning, smoothing, and short clips; avoid player-name claims |
| Team colors confuse clustering | Similar kits, lighting, shadows | Add manual correction and temporal smoothing |
| Video/event time is offset | Broadcast edits and stops | Use per-period offsets; validate with multiple events |
| Coordinate conventions mismatch | Sources differ in origin, dimensions, direction | Use one canonical transform module and tests |
| Dashboard is slow | Grid models and frame rendering are expensive | Cache/precompute; lower analytics update frequency |
| Data/video redistribution issues | Access rights differ from reuse rights | Keep raw assets local; publish code and allowed derived media only |

## Claims to avoid

Do not claim:

- “Real-time professional soccer analytics” unless you truly have legal live input and reliable ingest.
- “Player identification” if you only have tracker IDs.
- “Exact player positions” from unstable broadcast calibration.
- “Expected threat” if you only built a heuristic spatial score.
- “Model probability” without defining what the model output means and validating it.

Prefer language such as:

- “Replay-synchronized simulated-live prototype.”
- “CV-projected team-level positions.”
- “Model-based pitch-control estimate.”
- “Experimental player/ball tracking.”
- “Transparent baseline xG model.”

## Scope-control decision tree

<details>
<summary><strong>If CV is taking too long</strong></summary>

Prioritize, in order:

1. Complete the event dashboard.
2. Add replay synchronization.
3. Add reference tracking and spatial model.
4. Publish a manual-calibration CV proof-of-concept on one short clip.
5. Defer automated field landmark detection and player identity.

A polished event + tracking + spatial application is already a very strong portfolio project.

</details>

<details>
<summary><strong>If xG data/modeling becomes difficult</strong></summary>

1. Display provider xG with correct attribution.
2. Train only a distance + angle logistic-regression baseline.
3. Focus on calibration, feature interpretation, and clean documentation.
4. Do not overcomplicate the model with noisy/poorly documented features.

</details>

<details>
<summary><strong>If video cannot be publicly shared</strong></summary>

- Keep video files out of Git.
- Provide a setup script/instructions for authorized local users.
- Publish app screenshots, pitch visualizations, anonymized derived tables, and code.
- Use only media that the relevant license/terms permit in public demos.

</details>

---

# 18. Stretch Goals

Complete these only after the core project works end to end.

<details>
<summary><strong>Advanced computer vision</strong></summary>

- [ ] Automatic pitch-line and field-keypoint detection.
- [ ] Camera motion estimation and homography tracking between recalibrations.
- [ ] Player re-identification across camera cuts.
- [ ] Jersey-number OCR for identity candidates.
- [ ] Ball trajectory modeling with a Kalman filter.
- [ ] Video-only event detection for shots, passes, or set pieces.
- [ ] Fine-tuning a detector on soccer-specific annotations.

</details>

<details>
<summary><strong>Advanced analytics</strong></summary>

- [ ] Expected-threat model based on state transitions across pitch zones.
- [ ] Passing-lane obstruction model using opponent positions.
- [ ] Possession-value model incorporating xG probability after subsequent actions.
- [ ] Counterpressing/pressure-intensity indicators.
- [ ] Off-ball run detection.
- [ ] Formation inference and formation changes over time.
- [ ] Player role clustering from spatial behavior.
- [ ] Network centrality metrics for passing networks.

</details>

<details>
<summary><strong>Engineering enhancements</strong></summary>

- [ ] FastAPI backend with WebSocket state updates.
- [ ] React/TypeScript frontend.
- [ ] Dockerized reproducible deployment.
- [ ] DuckDB query layer for multiple-match analytics.
- [ ] Experiment tracking for models and calibration parameters.
- [ ] GPU batch-processing job pipeline.
- [ ] Automated report generation after a selected match.

</details>

---

# 19. Definition of Done

## Minimum viable portfolio version

- [ ] Data ingestion is reproducible from documented open sources.
- [ ] Event data is normalized to a documented coordinate/time standard.
- [ ] Dashboard displays interactive pass maps, pass network, xG timeline, and play-by-play.
- [ ] Video and events synchronize for at least one selected match/clip.
- [ ] Reference tracking animates players/ball on a top-down pitch.
- [ ] One custom spatial analytic, preferably pitch control, is implemented and explained.
- [ ] One transparent xG baseline is trained or provider xG is clearly shown with attribution.
- [ ] Unit tests cover transformations and core model invariants.
- [ ] README explains architecture, sources, setup, findings, limitations, and attribution.
- [ ] A 3–5 minute demo and one written case study are ready.

## Excellent completed version

- [ ] All MVP requirements are met.
- [ ] CV detects and tracks participants over a short clip.
- [ ] Homography maps player foot points to the tactical pitch.
- [ ] Calibration quality is quantified with reprojection error.
- [ ] CV-derived positions are compared with reference tracking when possible.
- [ ] Pitch-control maps update during replay.
- [ ] A selected pass/shot includes an interpretable spatial explanation.
- [ ] Model assumptions and data sources are visible inside the dashboard.
- [ ] The application clearly distinguishes event data, reference tracking, CV projection, and fused estimates.

---

# Final Build Order

Use this order to maximize the chance of finishing with a polished project:

1. **Event dashboard:** passes, shots, provider xG, play-by-play, and match filters.
2. **Replay synchronization:** event click to video time and event-centered clips.
3. **Reference tracking:** Metrica-based animated tactical pitch and team-shape metrics.
4. **Spatial modeling:** pitch control and Space Gained.
5. **CV detection and tracking:** player-first; ball second.
6. **Homography and pitch projection:** manual landmarks before automation.
7. **Fusion and validation:** compare sources, quantify error, show confidence.
8. **Portfolio polish:** demo, case study, test coverage, attribution, and limitations.

The project is successful if it tells a trustworthy tactical story from a selected sequence, makes its spatial assumptions visible, and gives a viewer a clear connection between the video replay, event log, and tactical-pitch analytics.
