# Reading and publishing diagrams

[Home](README.md) · [Learning path](Start_Here_Learning_Path.md)

## Reader setup

Use GitHub’s rendered Markdown or open the **entire extracted repository** as an Obsidian vault. Keep the `figures` folder at the root and use Reading view. **Required community plugins: none.** You can keep restricted mode enabled. No TeX installation, network renderer or CSS snippet is needed for reading.

TikZJax, WaveDrom and Mermaid Zoom are optional tools for other workflows. Installing them does not repair a missing package declaration or a malformed drawing. This book does not distribute plugin binaries. Existing plugin installations in another vault can stay as they are.

## A three-part check

**1. Circuit.** You should see an AND gate with inputs A and B. Try A = 1 and B = 0. The output Y must be 0.

![Two-input AND gate](figures/circuits/and-gate.png)

**2. Timing.** A transfers once. During the wait, the source holds B.

![Offer and acceptance at five edges](figures/timing/offer.svg)

**3. Data flow.** The receiver returns readiness to the sender. The arrow back is essential.

```mermaid
flowchart LR
    S[Sender] -->|valid and data| R[Receiver]
    R -->|ready| S
```

| Symptom | What to check |
|---|---|
| Image missing or a broken link | Open [the PNG](figures/circuits/and-gate.png) and [the SVG](figures/timing/offer.svg) directly. If missing, extract the full download and keep the original folder names and letter case. |
| Raw TikZ or WaveDrom appears in a lesson | Check the branch and revision. Open the Markdown chapter in this edition. Files under `figures` are also provided for authors. |
| Only the flowchart is code | Switch from source/raw text to rendered Markdown. Use the built-in Mermaid renderer in Obsidian or [GitHub’s Markdown preview](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams). |
| Labels disappear at small sizes | Open the image at full size. Disable conflicting custom themes or snippets while testing. |

## Author workflow

| Relationship | Editable source | Reader sees |
|---|---|---|
| Gate, transistor, storage, RC network | Standalone CircuitikZ `.tex` in `figures/circuits` | Same-stem PNG |
| Sampled signals or protocol phases | WaveDrom JSON in `figures/timing` | Same-stem SVG with a prose caption |
| Plots, physical arrangements and trace tables | Self-contained SVG in `figures/illustrations` or `figures/timing` | SVG |
| Ownership, sequence, dependencies | A short native Mermaid fence in the chapter | A flowchart, state graph or sequence diagram |

Run commands from the repository root. Install only the tools for the format you edit.

- **Circuit authors** need Tectonic with its TeX bundle and Poppler’s `pdftoppm` on PATH. Run `python tools/circuits.py and-gate` to rebuild the [example source](figures/circuits/and-gate.tex). Omit the stem to rebuild all circuits. The first compilation may download packages. Each file loads `circuitikz` before the document. Brace labels containing an equals sign, as in `l={$I_A=0.4\,\mathrm A$}`.
- **Timing authors** need Node.js and npm. Run `npm ci --prefix tools --ignore-scripts`, then `node tools/waves.cjs`. Put each event letter on the sampled edge in the JSON source. The renderer places the letters above the signals and prints an event key below the trace. Use the caption to explain one consequence of the timing.
- **Illustration authors** should use a fixed SVG grid when position conveys meaning. For example, preserve the rows and columns of a systolic array. Give axes units, label signal directions and include a solid background so labels retain their contrast in both themes.
- **Mermaid authors** can edit the Markdown directly. Keep the graph narrow, give each edge one meaning and include the return path for stalls or errors. Check both light and dark themes.

Use relative Markdown image paths. Write a descriptive alternative and walk through one decision the figure supports. Identify qualitative timing explicitly. Keep rail names, polarity and junctions visible. Crossings without a dot are unconnected. Show incoming and outgoing state on the same side of the sampled edge throughout a trace.

Run `python tools/check.py` before publishing. Inspect the result at normal note width and in a narrow pane. Follow each arrow to its destination, check that text clears the wires, and compare sampled values with the caption. In a flowchart, name the relevant blocks in the prose so the explanation still works if the renderer moves them. Commit the editable source and the rendered image together.
