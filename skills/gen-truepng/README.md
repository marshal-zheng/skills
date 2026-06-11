# Gen TruePNG

Image generators love to say "transparent PNG." Too often, the file is not transparent at all.

Ask ChatGPT, Gemini, Qwen / Tongyi Qianwen, or another image generator for a product cutout, icon, device render, or UI asset, and the result may look right inside the chat UI. But when you download the image, the checkerboard is baked into the RGB pixels. There is no usable alpha channel, just a fake PNG that falls apart the moment you place it on a real background.

Gen TruePNG is an agent skill for turning those fake-transparent generated images into real alpha PNGs. It gives Codex, Claude Code, Cursor, and compatible agents a deterministic cleanup workflow for checkerboards, white/gray mattes, halos, jagged masks, and sparse edge fragments.

## The Fake PNG Problem

These are the kinds of outputs that motivated this skill. They visually promise transparency, but the checkerboard is part of the image data.

| ChatGPT fake PNG preview | Gemini fake PNG preview |
| --- | --- |
| ![ChatGPT image output with fake checkerboard transparency](assets/examples/chatgpt-fake-png-ui.png) | ![Gemini image output with fake checkerboard transparency](assets/examples/gemini-fake-png-ui.png) |

ChatGPT and Gemini examples where the preview suggests transparency, but the downloaded image contains opaque checkerboard pixels.

## What Gen TruePNG Does

Run the skill on the generated image file, not on the full chat screenshot. The bundled script removes the fake background, repairs common edge artifacts, and produces a real RGBA PNG that can be composited on light, dark, or brand-colored surfaces.

| Real transparent PNG | Dark background preview |
| --- | --- |
| ![Gen TruePNG real transparent PNG output](assets/examples/rack-true-transparent.png) | ![Rack image after Gen TruePNG cleanup composited on a dark background](assets/examples/rack-after-dark-preview.png) |

Left: the real transparent PNG output. Right: the same output composited on a dark background to make edge cleanup easy to inspect.

It is intentionally not a universal background remover or an AI matting model. It is focused on the common generated-image failure mode where the intended transparent background is visually obvious, but the file itself is wrong.

## Install

If you use [skills.sh](https://www.skills.sh/) / the Vercel skills CLI after this repository is public:

```bash
npx skills add marshal-zheng/skills --skill gen-truepng
```

You can also install it manually by copying the skill folder into your agent's skills directory.

| Agent | Typical location |
| --- | --- |
| Codex user skill | `~/.agents/skills/gen-truepng` |
| Codex repo skill | `<repo>/.agents/skills/gen-truepng` |
| Claude Code | `~/.claude/skills/gen-truepng` or `<repo>/.claude/skills/gen-truepng` |
| Cursor / compatible agents | `<repo>/.cursor/skills/gen-truepng` |

Codex reads skills from `.agents/skills` locations and loads the full `SKILL.md` only when the skill is invoked or matched by description. The normal use case is chat-first: install the skill, then ask your agent to process the image.

## Use It In Chat

Invoke it directly:

```text
$gen-truepng Convert ./assets/generated-rack.png into a real transparent PNG.
Save the output next to the source and preview it on a dark background before replacing anything.
```

Or let the agent match it implicitly:

```text
This image came from Gemini and the checkerboard is fake transparency.
Please convert it to a real transparent PNG and clean the edge halo.
```

For batch work:

```text
$gen-truepng Process every generated fake-transparent image in ./product-renders.
Keep original files untouched, write outputs to ./product-renders-transparent,
and report any images that already contain a real alpha channel.
```

## What It Cleans

- Bright neutral checkerboard backgrounds.
- Edge-connected white or gray matte residue.
- Light halos next to transparent edges.
- Sparse or fragmented one-pixel border artifacts.
- Jagged hard masks through light alpha feathering.

The defaults are conservative because generated product images often contain real gray, white, metallic, or near-neutral details near the object edge. Gen TruePNG tries to preserve those details instead of erasing them aggressively.

## What The Agent Does

When the skill is selected, the agent follows this workflow:

1. Inspect the input image and check whether it already has an alpha channel.
2. Use the bundled deterministic converter for RGB fake-transparent images.
3. Preserve existing transparent PNGs unless `--process-existing-alpha` is explicitly needed.
4. Generate a temporary output first when tuning thresholds.
5. Preview the result against a dark background.
6. Verify alpha-channel statistics before reporting completion.
7. Keep originals untouched unless the user explicitly asks to overwrite.

## Manual Fallback

If you want to run the bundled converter yourself:

```bash
python3 -m pip install pillow numpy
python3 scripts/gen-truepng.py input.png -o output.png
```

Batch example:

```bash
python3 scripts/gen-truepng.py ./assets -o ./transparent-assets --recursive
```

Show all options:

```bash
python3 scripts/gen-truepng.py --help
```

## Tuning Notes

| Symptom | First adjustment |
| --- | --- |
| White or gray edge remains | Ask the agent to increase `--edge-bg-passes` slightly, or lower `--halo-min` toward `180` after checking that gray body parts are preserved. |
| Gray product panels are erased | Ask the agent to raise `--edge-bg-min`, lower `--edge-bg-passes`, or use `--no-edge-bg`. |
| Dotted bottom or side residue remains | Ask the agent to increase `--fragment-edge-ratio` toward `0.6`. |
| Edge looks jagged | Ask the agent to increase `--feather-radius` to `0.8` or `1.0`. |
| Edge looks too soft or thin | Ask the agent to lower `--feather-radius` to `0.4`, or set `--feather-radius 0`. |
| Existing transparent PNG changed unexpectedly | Ask the agent to re-run without `--process-existing-alpha`. |

Tune one value at a time and inspect the output against a dark background. Product edges often contain real gray details that can look similar to matte residue.

## Verification

The skill asks the agent to verify both pixels and preview output. A good result should have:

- No checkerboard pixels or white-gray fragments around the outer edge.
- No missing object body areas.
- Some partial-alpha pixels when anti-aliased edges are expected.
- A bounding box that matches the real object silhouette.

## Project Layout

```text
gen-truepng/
├── LICENSE
├── README.md
├── SKILL.md
├── assets/
│   └── examples/
└── scripts/
    └── gen-truepng.py
```

`SKILL.md` is the agent-facing contract. `scripts/gen-truepng.py` is the deterministic implementation the agent can run when the skill triggers. `assets/examples/` contains the documentation images used in this README.

## Limitations

- It does not understand object semantics.
- It may need tuning when the object contains very bright neutral surfaces near the edge.
- It will not reconstruct missing, blurred, or compressed product details.
- It outputs PNG only.
- It is not affiliated with OpenAI, Google, Alibaba, or any AI provider.

## Contributing

Issues and pull requests are welcome. Useful contributions include:

- Real-world before and after samples that expose edge cases.
- Safer default thresholds for generated product cutouts.
- Regression fixtures for checkerboard, matte, halo, and fragmented-edge cases.
- Documentation improvements for non-destructive agent workflows.

Please keep behavior deterministic and prefer small, focused test images over large binary fixtures.

## License

MIT. See `LICENSE`.
