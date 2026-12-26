# Yellow Gorgonian Measurement with Pi3X and Vista4D: Code Guide

**ECE 181 · UC Santa Barbara · Fall 2026**

This folder holds every file we changed or added on top of the [Vista4D](https://github.com/Eyeline-Labs/Vista4D) repository between October and December 2026 to measure yellow gorgonians in ROV video. It explains how to set the code up and run it, what each file does, why we made the changes we did, and what we found. For a short project overview, see the [repository README](../README.md).

> **The Vista4D repository must be installed to use these files.** `Used Edited Code/` is not a standalone program: it is a set of files that replace or add to files in a Vista4D clone. On their own they will not run.

## Contents

1. [Summary](#1-summary)
2. [Folder guide](#2-folder-guide)
3. [Requirements](#3-requirements)
4. [Setup](#4-setup)
5. [How to run](#5-how-to-run)
6. [File-by-file guide](#6-file-by-file-guide)
7. [Design choices](#7-design-choices)
8. [Results](#results)


## 1. Summary

**What this code does:**

1. **Vista4D's preprocessing script** runs [Pi3X](https://github.com/yyfz/Pi3) on short clips of an ROV dive. For each clip it writes depth maps in metres, camera poses and camera intrinsics.
2. **Vista4D's Camera UI** loads one clip as a 3D point cloud.
3. **Our measurement tool** (`custom/vista_measurement.py`, hooked into the UI by a patch to `main.py`) turns two clicks into a length in metres and logs it to a CSV file.
4. **Our memory changes** to Pi3X and Vista4D let 10-second clips fit on our GPUs.

**Goal:** estimate the length, width and height of each yellow gorgonian using only the video, with no lasers or reference objects for scale.

## 2. Folder guide

```text
Fall2026/
├── README.md                 # This file
├── Instructions.md           # Course guidelines for organising the project
├── Used Edited Code/         # Copy the contents of this folder into the root of a Vista4D clone
│   ├── cam_ui/               # Vista4D Camera UI (server patched for measuring)
│   ├── custom/               # Our measurement tool, its patch, annotations and measurement CSVs
│   ├── pi3/                  # Pi3 / Pi3X model code (memory changes)
│   ├── scripts/              # Vista4D preprocessing, rendering and inference scripts
│   └── utils/                # Vista4D utilities (reconstruction, point clouds, media)
└── results/                  # Result images and other outputs
```

**Folder structure:** `Used Edited Code/` mirrors the folder layout of the Vista4D repository, so each file lands in the right place when copied. It also contains a few unchanged copies of Vista4D files, which [Section 6](#6-file-by-file-guide) marks.

**Backups:** files ending in `.backup` or `.before_*`, the `vista_measurement_v1/v2/v3.tar.gz` archives and `custom/measurements_original/` are backups. We made them at different iterations of the code and the measurements.

## 3. Requirements

- **Vista4D repository:** a clone of <https://github.com/Eyeline-Labs/Vista4D>. We compared our files against commit `0aebdee`.
- **Software:** a conda environment with Vista4D's dependencies, installed as Vista4D's README describes. At that commit, Vista4D's README asks for:
  - Python 3.12,
  - CUDA 12.8,
  - PyTorch 2.10.0 / torchvision 0.25.0,
  - `requirements.txt`, Flash Attention and XFuser,
  - Node.js for the Camera UI's React frontend.
- **Model weights:** Pi3X (`yyfz233/Pi3X` on Hugging Face) is downloaded automatically the first time Vista4D's preprocessing runs. SAM3 needs access granted on Hugging Face and `hf auth login`, as Vista4D's README explains.
- **Hardware we used:** UCSB mllab machines, mostly mllab01 and mllab03. mllab01 has:

  | | mllab01 |
  |---|---|
  | GPU model | NVIDIA RTX A4000 |
  | GPU count | 2 |
  | VRAM per GPU | 16 GB |
  | Total GPU VRAM | 32 GB |
  | CUDA compute capability | 8.6 |

  If two GPUs are present, Pi3X's point head is moved to the second GPU automatically (see `utils/recon_and_seg/recon_pi3.py`).
- **Input files:**
  - the ROV dive video `00002016080720454000.mp4` (1920 × 1080, 30 fps),
  - its CVAT annotation file, `Used Edited Code/custom/00002016080720454000.xml`, provided by Charvi Mendiratta.
  
  The video is not included in this repository.
- **To view the Camera UI from another computer:** SSH access to the GPU machine.

## 4. Setup

Run these from the folder where you want the Vista4D clone. Replace `<path-to-ECE-181-Project>` with the path of this repository.

```bash
# 1. Get Vista4D
git clone https://github.com/Eyeline-Labs/Vista4D.git
cd Vista4D

# 2. Install Vista4D exactly as its README describes (conda environment, CUDA, PyTorch,
#    requirements.txt, Flash Attention, Node.js for the Camera UI), then activate it:
conda activate vista4d

# 3. Copy our edited and added files on top of the clone (run from the Vista4D root)
cp -R "<path-to-ECE-181-Project>/Fall2026/Used Edited Code/." .
```

**After step 3:**
- Our versions replace the matching Vista4D files.
- The `custom/` folder is added at the Vista4D root.
- The Camera UI server already includes the measurement patch, so you don't need to apply `custom/vista_measurement.patch` again.

**Video and annotations:** put the source video somewhere inside the Vista4D clone, for example `media/00002016080720454000.mp4`. The annotation file is already in `custom/`.

## 5. How to run

Run every command from the **Vista4D root folder** with the conda environment active, unless the step says otherwise.

### Step 1: Cut clips around the yellow gorgonians

We cut 29 clips of 10 seconds or less with terminal commands. To choose where to cut, we read the yellow-gorgonian timestamps in the CVAT file: its frame numbers match the video's frame numbers at 30 fps.

Clips are named `00002016080720454000_fNNNNN_MMmSSs.mp4`, where `NNNNN` is the start frame and `MMmSSs` the start time. For example, with ffmpeg, a 10-second clip starting at frame 2768 (1 min 32.27 s):

```bash
ffmpeg -ss 92.267 -i media/00002016080720454000.mp4 -t 10 -an -c:v libx264 -crf 16 \
  media/clips/00002016080720454000_f02768_01m32s.mp4
```

### Step 2: Resample each clip to 10 fps

Keep every 3rd frame, which turns 30 fps into 10 fps. We often did this step locally in a terminal instead.

```bash
ffmpeg -i media/clips/<clip>.mp4 -an \
  -vf "select=not(mod(n\,3)),setpts=N/(10*TB)" -r 10 \
  -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p \
  media/clips_10fps/<clip>.mp4
```

### Step 3: Reconstruct each clip with Pi3X

```bash
python -m scripts.preprocess.recon_and_seg_single \
  --video_path media/clips_10fps/<clip>.mp4 \
  --output_folder results/clips_10fps/<clip>/recon_and_seg \
  --recon_method pi3 --pi3_model_id yyfz233/Pi3X \
  --num_frames <number of frames in the clip> \
  --height 720 --width 1280 \
  --pi3_pixel_limit 100000 
  --seg_keywords --save_vis
```

**What the options do:**
- **`--num_frames`:** set it to the clip's frame count. You can get it with `ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 <clip>.mp4`.
- **`--seg_keywords` with no keywords:** SAM3 still runs but labels no objects (see [Section 7](#7-design-choices)).

**Output in `results/clips_10fps/<clip>/recon_and_seg/`:**
- `cameras.npz`: camera poses and intrinsics,
- `depths/`: depth maps,
- masks,
- `video.mp4`.


### Step 4: Start the Camera UI

```bash
bash cam_ui/startup.sh
```

This starts three parts:
- the Viser 3D viewer (port 9997),
- the FastAPI backend (port 9998),
- the React frontend (port 9999).

**Opening the UI:** if the UI runs on a remote GPU machine, forward the two ports from your own computer, then open <http://localhost:9999>:

```bash
ssh -N -L 9999:localhost:9999 -L 9997:localhost:9997 <user>@<gpu-machine>
```

### Step 5: Measure

1. **Load the clip.** In the UI, enter `results/clips_10fps/<clip>/recon_and_seg` in **Folder path** and click **Load**.
2. **Pause on the first frame.** We measured every gorgonian there.
3. **Turn on measuring.** In the Viser panel, tick **Measurement mode**. **Scene** is filled in from the clip's folder name and also names the CSV file. Our CSVs use clip-group names instead, such as `4-9`.
4. **Pick the two points.** Click point **A** (shown in green), then point **B** (shown in blue). The yellow line and label show the distance in metres (est.). A third click clears both points.
5. **Fill in the details.** Enter an **Organism ID** (for example `Yellow gorgonian 3`), choose a **Dimension** (`length`, `width`, `height`, `distance`, `reference` or `other`) and add any **Notes**.
6. **Log it.** Click **Log measurement**. The row is added to `custom/measurements/<scene>.csv`. Logging needs A, B and an Organism ID, and the same measurement can't be logged twice. Repeats of the same organism and dimension are numbered automatically.

**CSV columns:**
- `timestamp`, `scene`, `organism_id`, `dimension`, `repeat`, `paused_frame`,
- `mode_A`, `mode_B`: which point cloud each point came from (see [Section 7](#7-design-choices)),
- `A_x_m`, `A_y_m`, `A_z_m`, `B_x_m`, `B_y_m`, `B_z_m`, `estimated_m`, `notes`.

Coordinates are in metres, relative to the clip's first camera: x right, y down, z forward.

## 6. File-by-file guide

**Status key:**
- **Modified:** changed from Vista4D. The change is described.
- **Added:** new, written for this project.
- **Unchanged:** an identical copy of the Vista4D file, kept so the folder mirrors the repository.

### `Used Edited Code/custom/`: our measurement tool and data

| File | Status | What it does |
|---|---|---|
| `vista_measurement.py` | Added | The measurement tool used inside the Camera UI. **Picking:** `pick_point` casts the click ray and returns the nearest real reconstructed point that the ray passes through. It checks each point as a small square of the UI's point size (0.003), keeps only valid points in front of the camera, and works through 200,000 points at a time. **Point clouds:** the `Measurement` class tracks the current frame's point cloud and the static background cloud. **On screen:** it draws points A and B, the line and the label. **Coordinates:** it converts points to the first camera's coordinates as (p − t₀)·R₀, so the length is ‖B − A‖. **Panel and logging:** it adds the Viser panel described in Step 5 and writes the CSVs. A lock keeps clicks from running at the same time as scene updates. |
| `vista_measurement.patch` | Added | The changes made to `cam_ui/python_server/main.py` to connect the tool, kept for reference. The copy of `main.py` in this folder already includes them. |
| `00002016080720454000.xml` | Added | CVAT annotations for the dive video, provided by Charvi Mendiratta, used to find where yellow gorgonians appear. |
| `measurements/*.csv` | Added | The final measurements, one file per clip group (`1`, `2`, `3`, `4-9`, `10-11`, `12-17`, `18`, `19`, `21-24`, `25-29`). Gorgonians are numbered 0–14. |
| `measurements_original/*.csv` | Added (backup) | The same measurements before the gorgonians were renumbered to 0–14. The lengths are identical. |
| `vista_measurement_v1/v2/v3.tar.gz` | Added (backup) | Earlier versions of the tool. **v1:** picking only. **v2:** adds the Log button and the CSV. **v3:** one CSV per scene, Scene filled from the folder name, and a guard against logging twice. `vista_measurement.py` is v3. |

### `Used Edited Code/cam_ui/`: Vista4D Camera UI

| File | Status | What it does |
|---|---|---|
| `python_server/main.py` | Modified | The UI server: loads a `recon_and_seg` folder, turns each frame's depth into a 3D point cloud and serves it through Viser. **Our changes:** imports the measurement tool; marks each static background point as valid or not (finite, depth > 0, not sky); hands the frame and static point clouds to the tool; locks scene updates so they don't overlap with measuring; clears measurements when playback starts and on reset; starts the tool at launch. |
| `python_server/edits.py` | Unchanged | Vista4D's point cloud editing backend. |
| `startup.sh` | Unchanged | Starts the Viser, FastAPI and React parts of the UI. |
| `react_app/` | Unchanged | Vista4D's React frontend (source, `package.json`, built `dist/`). |
| `fonts/` | Unchanged | Fonts used by the UI. |
| `exported_cameras/output_cameras.npz` | Unchanged output | A camera path exported from the UI. It isn't used by the measurement steps. |

### `Used Edited Code/pi3/`: Pi3 / Pi3X model

| File | Status | What it does |
|---|---|---|
| `models/pi3x.py` | Modified | The Pi3X model. **Point head in chunks:** runs 4 frames at a time on the point head's own GPU and gathers the results on the first GPU. **No pose mask:** when no camera poses are given, it skips building a pose mask that was never used, which saves about 2.6 GB at 100 frames. **No confidence head:** skips it (`conf = None`). Vista4D's `recon_pi3.py` doesn't read the confidence output. |
| `models/pi3x.py.before_mask_fix`, `.before_skip_conf` | Backup | `pi3x.py` before the pose-mask change and before the confidence change. |
| `models/layers/attention.py` | Modified | Normalises the attention queries and keys in place, 4,096 tokens at a time. It only runs without gradients, which is the case during inference. |
| `models/layers/block.py` | Modified | Runs each transformer block's MLP 4,096 tokens at a time. |
| `models/layers/camera_head.py` | Modified | Computes the small 3 × 3 rotation SVDs on the CPU. |
| `models/layers/*.backup` | Backup | The three files above before our changes, identical to Vista4D's. |
| `models/pi3.py` | Unchanged | The original π³ model. |
| `models/layers/conv_head.py`, `pos_embed.py`, `prope.py`, `transformer_head.py` | Unchanged | Pi3X's convolutional point head, position encodings, camera-aware attention and transformer decoders. |
| `models/dinov2/` | Unchanged | The DINOv2 image encoder used by Pi3X. |
| `pipe/pi3x_vo.py` | Unchanged | Pi3X visual-odometry pipeline (not used here). |
| `utils/basic.py`, `geometry.py`, `debug.py` | Unchanged | Image loading, geometry helpers and debugging helpers. |

**Effect on the output:** none of the memory changes alters Pi3X's depth, cameras or metric scale. Only the confidence map is dropped.

### `Used Edited Code/scripts/`: Vista4D scripts

| File | Status | What it does |
|---|---|---|
| `preprocess/recon_and_seg_single.py` | Unchanged | Runs 4D reconstruction (Pi3X or DA3) and SAM3 segmentation on one video and saves the depths, cameras and masks. Used in Step 3. |
| `preprocess/example_recon_and_seg_single.sh` | Modified | Vista4D's example reconstruction script, with the Pi3X pixel limit lowered from 255,000 to 100,000. |
| `preprocess/render_single.py` | Modified | Renders the point cloud from new cameras. **Our change:** adds a `--boxes_3d` option for drawing 3D boxes. The helper file it needs was removed, so this option no longer works. |
| `inference/inference.py` | Modified | Vista4D / Wan 2.1 inference. **Our change:** loads and offloads the model on the CPU in bfloat16 to save GPU memory. Not used for the final measurements. |
| `inference/*.backup` | Backup | `inference.py` before our change. |
| `preprocess/render_eval.py`, `inference/inference_eval.py`, other `example_*.sh` | Unchanged | Vista4D's evaluation and example scripts. |

### `Used Edited Code/utils/`: Vista4D utilities

| File | Status | What it does |
|------|--------|--------------|
| `recon_and_seg/recon_pi3.py` | Modified | Loads Pi3X and runs it on a video. **Before Pi3X:** resizes frames so that both sides are multiples of 14 and the frame stays under the pixel limit. **After Pi3X:** fits the focal length, builds depth maps and intrinsics, makes frame 0 the origin and resizes the outputs back to the video's size. **Our change:** if two or more GPUs are present, moves Pi3X's point head to the second GPU. |
| `point_cloud/point_cloud.py` | Modified | Turns depth maps into point clouds and renders them. **Our change:** an optional compact visibility format. Instead of a points × frames table, it stores one origin frame and one static flag per point. |
| `point_cloud/render_video.py` | Modified | Uses the compact visibility format for standard renders. |
| `point_cloud/*.backup`, `*.before_compact` | Backup | The two files above at earlier iterations. |
| `recon_and_seg/recover_focal_shift.py` | Unchanged | Fits a focal length and a depth shift so that Pi3X's 3D points line up with the pixels they came from (adapted from MoGe). |
| `media.py` | Unchanged | Video and image reading and writing, and `focal_to_intrinsics`. |
| `misc.py` | Unchanged | Memory cleanup helper. |
| `point_cloud/edit.py`, `filter.py`, `preprocess.py` | Unchanged | Point cloud edits, depth outlier filtering and scene preprocessing. |
| `recon_and_seg/recon_da3.py`, `seg_sam3_*.py` | Unchanged | Depth Anything 3 reconstruction and SAM3 segmentation. |


## 7. Design choices

- **Memory changes instead of chunking.** At 30 fps, Pi3X could reconstruct only about 70 frames (around 2 seconds) on our GPUs. Changing how memory is used ([Section 6](#6-file-by-file-guide)) and lowering the frame rate let us reconstruct whole clips as one larger point cloud, which is what we wanted. This made splitting videos into chunks unnecessary.
- **10 fps.** Keeping every 3rd frame of 30 fps video is a clean sampling step, and the point cloud quality didn't suffer at the lower frame rate. It also let us reconstruct the longest possible clip.
- **100,000-pixel limit.** This was a lower setting that ran on our machines. After the memory changes, about 150,000 pixels also ran, but we kept 100,000 so that all measurements were made under the same setting.
- **Empty `--seg_keywords`.** We observed that SAM3 didn't segment the static objects we cared about. When we cut out the sky, everything became black. SAM3 still runs, but with no keywords it labels nothing.
- **No Wan 2.1.** We moved away from Wan 2.1 to focus on measuring with Pi3X:
  - **Hallucinations:** a text prompt could change the background wherever the point cloud had no points.
  - **No way to measure it:** we had no good measure of its output.
  - **Too slow:** one run took over an hour and a half on our hardware.
  
  It may still be useful later.
- **First frame only.** There were ideas for measuring across frames. To keep measurements consistent, save time and avoid code we didn't fully understand, every measurement was taken on the first frame of its clip.
- **How each dimension was measured.** Each is the Euclidean distance between two clicked points:
  - **Length:** horizontal, across the widest part of the front of the gorgonian's fan.
  - **Width:** front to back, as seen from the camera, so it is close to a depth.
  - **Height:** from a point at the top to a point near the bottom.
- **Which point cloud a click lands on.** The tool picks the nearest valid point along the click ray from the frame's point cloud and, when it is shown, the static background cloud. The CSV records which one each point came from, in `mode_A` and `mode_B`: `original` is the frame cloud, `static` is the background cloud. Of the 69 logged rows, 6 used the frame cloud for both points, 28 used one of each and 35 used the static cloud for both.
- **Repeats.** A measurement was repeated only if the first attempt was wrong. We used the last logged repeat.
- **Coordinates in the first camera's frame.** Vista4D makes frame 0's camera the origin, so every coordinate is in metres relative to where the camera was at the start of the clip (x right, y down, z forward). The y axis therefore points down from the camera's view, not straight down in the world.

##8. Results

Per-gorgonian values from `Used Edited Code/custom/measurements/`. All values are in Pi3X's estimated metres, measured on the first frame of each clip.

| # | Clips | Length | Width | Height |
|---|-------|--------|-------|--------|
| 0 |   1   | 0.905  | 0.178 |  1.629 |
| 1 |   1.  |  0.603 | 0.194 |  0.822 |
| 2 |   2.  |  0.622 | 0.305 |  0.678 |
| 3 |   3.  |  0.950 | 0.170 |  1.369 |
| 4 |  4–9  |  2.176 | 1.354 |  2.140 |
| 5 |  4–9  |  0.600 | 0.452 |  1.655 |
| 6 | 10–11 |  0.919 | 0.322 |  0.844 |
| 7 | 12–17 |  2.514 | 0.263 |  3.391 |
| 8 |   18  |  1.172 | 0.189 |  0.962 |
| 9 |   18  |  0.149 | 0.153 |  0.327 |
| 10 |  19  |  0.525 | 0.186 |  0.951 |
| 11 |  19  |  1.324 | 0.216 |  1.210 |
| 12 | 21–24 | 1.294 | 0.305 |  0.759 |
| 13 | 25–29 | 1.144 | 0.218 |  1.035 |
| 14 | 25–29 | 0.215 | 1.192 |  1.332 |

**Summary (n = 15):**

| Measure | Mean | Median | SD |
|---------|------|--------|----|
| Length (m) | 1.008 | 0.919 | 0.653 |
| Width (m) | 0.380 | 0.218 | 0.372 |
| Height (m) | 1.273 | 1.035 | 0.741 |

**Notes on the values:**
- **Large gorgonians:** gorgonians 4 and 7 are much larger than the rest and raise the means, so the medians are the better summary.
- **Gorgonian 14:** its width (1.19 m) is larger than its length (0.22 m), so it may have been measured side-on.

Result images and other outputs are in [`results/`](results/).

