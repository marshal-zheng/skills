# Skills

Reusable agent skills for Codex, Claude Code, Cursor, and other AI coding agents.

## Available Skills

### Gen TruePNG

ChatGPT, Gemini, Qwen / Tongyi Qianwen, and similar image generators often return "transparent PNGs" that are not transparent at all. The preview looks right, but the downloaded file contains baked-in checkerboard pixels, bright mattes, or halo residue.

`gen-truepng` gives an agent a deterministic workflow for converting those fake-transparent outputs into real alpha PNG assets. It is tuned for conservative cleanup: remove checkerboards, white/gray edge halos, jagged masks, and sparse border fragments while preserving product details.

**Fake transparent previews**

| ChatGPT | Gemini |
| --- | --- |
| ![ChatGPT fake transparent PNG preview](skills/gen-truepng/assets/examples/chatgpt-fake-png-ui.png) | ![Gemini fake transparent PNG preview](skills/gen-truepng/assets/examples/gemini-fake-png-ui.png) |

**After real-alpha cleanup**

| Real transparent PNG | Dark background preview |
| --- | --- |
| ![Gen TruePNG real transparent PNG output](skills/gen-truepng/assets/examples/rack-true-transparent.png) | ![Gen TruePNG result on a dark background](skills/gen-truepng/assets/examples/rack-after-dark-preview.png) |

```bash
npx skills add marshal-zheng/skills --skill gen-truepng
```

After installing, ask your agent in chat to process the generated image; the bundled script is there for the agent to run as a deterministic helper.

Learn more: [skills/gen-truepng](skills/gen-truepng)

## Repository Layout

```text
skills/
└── gen-truepng/
    ├── SKILL.md
    ├── README.md
    ├── scripts/
    └── assets/
```

Each skill is a self-contained directory with a required `SKILL.md` and optional scripts, references, examples, or assets.

## License

Skills in this repository are published under the license declared in each skill directory.
