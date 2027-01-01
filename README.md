# Measuring Yellow Gorgonians from ROV Video with Pi3X and Vista4D

**ECE 181 project · UC Santa Barbara · Fall 2026**

This project estimates the size of yellow gorgonians (fan-shaped deep-sea corals) from underwater ROV video, using only the video itself. We use [Pi3X](https://github.com/yyfz/Pi3) to reconstruct each video clip in 3D with an approximate metric scale, and we added a measurement tool to [Vista4D](https://github.com/Eyeline-Labs/Vista4D)'s Camera UI so that clicking two points on the 3D point cloud gives the distance between them in metres.

The full run instructions, the file-by-file guide and the design choices are in [`Fall2026/README.md`](Fall2026/README.md).

## Goal

Marine scientists study deep-sea ROV video, but measuring the animals in it usually needs a scale reference such as paired lasers. This footage has no laser scale and no reference objects. We wanted to see how far a learned 3D reconstruction model could go on its own: turn the video into a 3D point cloud in metres, then measure each yellow gorgonian's length, width and height in that point cloud.

## How it works

1. **Input:** one ROV dive video (1920 × 1080, 30 fps) and a CVAT annotation file that marks where yellow gorgonians appear.
2. **Clips:** using the annotation timestamps, we cut 29 short clips (10 seconds or less) around the yellow gorgonians and resampled them from 30 to 10 fps.
3. **3D reconstruction:** Vista4D's preprocessing runs Pi3X on each clip. Pi3X takes only RGB frames and predicts, for every pixel, a 3D point, a camera pose for every frame and one metric scale for the clip. Vista4D turns this into depth maps and camera intrinsics.
4. **Measuring:** Vista4D's Camera UI shows the clip as a 3D point cloud. Our measurement tool lets you click two points (A and B). It reports the straight-line distance between them and logs it to a CSV file.
5. **Results:** we measured 15 yellow gorgonians, each on the first frame of its clip.

To fit longer clips into GPU memory, we changed parts of Pi3X and Vista4D. Before the changes we could reconstruct only about 70 frames at 30 fps (around 2 seconds of video). After them, with 10 fps clips, we could reconstruct full 10-second clips.

We started with Vista4D's full pipeline, which also uses SAM3 for segmentation and a Wan 2.1 video diffusion model to render new camera views. We stopped using Wan 2.1:

- **Hallucinations:** it invented background content wherever the point cloud had no points.
- **No way to measure it:** we had no good measure of its output quality.
- **Too slow:** a single run took over an hour and a half on our hardware.

## Results

All values are in Pi3X's estimated metres, over n = 15 yellow gorgonians:

| Measure | Mean | Median | SD |
|---------|------|--------|----|
| Length (m) | 1.008 | 0.919 | 0.653 |
| Width (m) | 0.380 | 0.218 | 0.372 |
| Height (m) | 1.273 | 1.035 | 0.741 |

Two large gorgonians (4 and 7) raise the means, so the medians are the better summary. The per-gorgonian values are in [`Fall2026/README.md`](Fall2026/README.md#results), and the raw measurements are in `Fall2026/Used Edited Code/custom/measurements/`.

## Limitations

- **Approximate scale:** every length depends on Pi3X's metric scale, which its authors describe as approximate. No laser or reference object was available to check it.
- **Labelled gorgonians only:** we measured only gorgonians that were labelled in the annotation file, at the moment they appeared in the clip. The video suggests that not all gorgonians were labelled, which may bias the sizes.
- **One measurement each:** each gorgonian was measured once, on one frame. A measurement was repeated only if it was taken wrongly the first time.

## Repository layout

```text
ECE-181-Project/
├── README.md                  # This overview
├── Vista4D Final Presentation.pptx  # Final presentation
└── Fall2026/
    ├── README.md              # Setup, run instructions, file-by-file guide, results
    ├── Instructions.md        # Course guidelines for organising the project
    ├── Used Edited Code/      # Files to copy into a Vista4D clone (Pi3X, scripts, utils, Camera UI, custom/)
    └── results/               # Result images and other outputs
```

The code in `Fall2026/` is not a standalone program. It needs an installed copy of the Vista4D repository, as described in [`Fall2026/README.md`](Fall2026/README.md).

## Acknowledgments

- **Professor B. S. Manjunath:** thank you for the opportunity to work on this project.
- **Mentorship on this project:**
  - Charvi Mendiratta (M.S. student), who also provided the gorgonian annotations,
  - Chandrakanth Gudavalli (Research Engineer),
  - Pushpita Joardar (Ph.D. student).
- **Timothy Lou:** for initial guidance on using the mllab resources.
- **The Vista4D team at Eyeline Labs:** for the [Vista4D](https://github.com/Eyeline-Labs/Vista4D) code that this project builds on.
- **The Pi3 authors:** for [π³ and Pi3X](https://github.com/yyfz/Pi3).
- **The marine science and computer vision researchers behind** [*Context-Driven Detection of Invertebrate Species in Deep-Sea Video*](https://arxiv.org/abs/2206.00718) (McEver et al.).

## References

- Vista4D: <https://github.com/Eyeline-Labs/Vista4D>
- π³ / Pi3X: <https://github.com/yyfz/Pi3> · paper: <https://arxiv.org/abs/2507.13347>
- R. A. McEver, B. Zhang, C. Levenson, A. S. M. Iftekhar, B. S. Manjunath, *Context-Driven Detection of Invertebrate Species in Deep-Sea Video*: <https://arxiv.org/abs/2206.00718>
