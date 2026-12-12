# Photo Tree

Circle anything in a photo (your cat, your friends, your coffee) and hang it all over a Christmas tree. Poke it, spin it, then save a 1080×1920 picture or a video with music.

Everything runs in the browser. Photos never leave the device: there is no upload and no backend.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The page: layout, panels, the lasso screen |
| `app.js` | Drawing (one 2D canvas, pseudo-3D), interactions, video opening/ending, synthesized music, export |
| `options.js` | **The single list of options** (tree shapes, colors, scenes, toppers, ornaments, hats, weather, openings, endings, music, looks, elf keywords). The page and `treelink.py` both read it |
| `treelink.py` | For agents: one sentence → design → link. Standard library only |
| `test_treelink.py` | `python3 -m pytest test_treelink.py` |
| `og.jpg` | Link preview image |

## Links agents can build

Plain query parameters, so any agent can write them by hand:

```
/tree/?style=lights&colors=midnight&backdrop=city&hat=antlers&intro=countdown&outro=fireworks&music=jingle&headline=Merry%20Christmas%2C%20Mochi
```

Lists are comma-separated (`ornaments=ball,star,heart`). Unknown values are ignored. The page's own "Copy a link" writes the same design as base64 JSON after `#`, and both forms are accepted.

```bash
python3 treelink.py "cozy cabin tree for my cat Mochi, from the Parkers"   # design + link
python3 treelink.py --schema > design.schema.json                         # JSON Schema of a design
python3 treelink.py --serve 8798                                          # POST {"text": "..."} → {"design", "by", "url"}
```

Without any model configured, designs come from keyword rules (the `elf` list in `options.js`). To let a model pick, set `TREE_LLM_URL` (any OpenAI-compatible `/chat/completions` endpoint), `TREE_LLM_MODEL` and optionally `TREE_LLM_KEY`. If it is missing, slow or returns bad JSON, the rules answer instead.

The page's "Ask the elf" box uses the rules built into the page. Point it at a running `--serve` with `<meta name="tree-agent" content="https://…">` to use the model instead.

## Video

`canvas.captureStream()` + `MediaRecorder`. MP4 (H.264 + AAC) where the browser supports it, otherwise WebM, and the page says which one you got. The music is generated live with Web Audio from public-domain melodies (Jingle Bells, Deck the Halls, We Wish You a Merry Christmas, Silent Night), so there is no licensed audio in the file.

## Thanks

Ideas, not code, came from [anvaka/atree](https://github.com/anvaka/atree) (the two-helix light tree), [Timo8848/gesture-Christmas_tree-3d_with_photo](https://github.com/Timo8848/gesture-Christmas_tree-3d_with_photo) (photos on a tree) and [wangxj26/starlit-christmas-tree](https://github.com/wangxj26/starlit-christmas-tree) (stardust gathering into a tree). Fonts: Great Vibes and Playfair Display (SIL Open Font License) from Google Fonts.
