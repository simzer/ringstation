# Ring Station

A walkable 3D model of a city inside a rotating ring space station, running in the browser with three.js.

The station is a torus 5 km across, spinning once every ~100 s for 1 g at street level. A European-style
city fills a ~300 m wide strip under a transparent glass-and-water vault, the street curves up into the
sky ahead and behind, and Earth, the stars and the hub wheel past overhead.

## Run it

It is a static page. Serve the folder with any web server and open `index.html`, for example:

```
python3 -m http.server 8765
```

then open http://localhost:8765/. (Opening the file directly does not work: the browser blocks loading the
data files from `file://`.) three.js and three-mesh-bvh load from the jsDelivr CDN.

## Controls

| Key | |
|---|---|
| W A S D | walk (Shift: run) |
| mouse | look (click to capture the pointer, or drag) |
| Space | jump |
| F | fly mode on/off — E / Q up / down, wheel: speed |
| P | back to the starting viewpoint |
| O | spin on/off (Earth and the stars turn once every 100 s) |
| N | night: the vault's electrochromic layer darkens the sky |
| [ ] | exposure − / + |
| B | bloom on/off |

On phones and tablets: the left stick walks (push it to the edge to run), dragging anywhere else looks, and
on-screen buttons jump, fly (▲ ▼ to rise and sink), reset the view, and toggle spin and night. Landscape works best.

Gravity points away from the ring's axis, so you can walk all the way round.

## What is in it

- **City:** procedural buildings, streets, trees and ~1,600 people, exported from a Blender scene.
- **Vault:** a balanced glass-masonry vault with hairline block seams, 2.7 m of water (light-teal sky),
  an outer containment pane and a debris skin; the water shimmers slightly.
- **Sky:** Earth at 600 km (NASA Blue Marble / Black Marble maps), filling a third of the sky; stars; the
  sun low over the sunward edge.
- **Hub:** primary and secondary mirrors (the city's daylight), the rotating hub with two flanges, the
  despun core with docks, radiators, and 24 thin spoke legs with cabins running on their rails.

## Files

- `index.html` — the whole viewer (three.js, shaders, controls).
- `data/` — the city geometry: `manifest.json`, one gzipped file per 10° ring sector, the people
  (`props.bin.gz`) and the Earth maps (`earth/`).
- `export_walk.py` — the Blender script that writes `data/` from the Blender scene
  (`blender -b ring_station.blend --factory-startup -P export_walk.py`). The Blender scene itself is not
  part of this repository.

## Credits

- [three.js](https://threejs.org/) and [three-mesh-bvh](https://github.com/gkjohnson/three-mesh-bvh) (MIT).
- Earth textures from the three.js examples (`examples/textures/planets/`), based on NASA imagery.
