# ElixirQuest integration

This fork is used as the 3D artifact builder for ElixirQuest panoramas.

ElixirQuest generates the 2:1 equirectangular panorama separately through
Vertex/Gemini Image Pro. WorldGen should not load Flux or generate the panorama
again for this path. The `pano` mode only estimates panorama depth and converts
the ready panorama into a splat or mesh artifact.

## CLI

```bash
worldgen-elixirquest \
  --object-id obj_250_250_example \
  --state-id default \
  --scene-id approach \
  --input-panorama /path/to/panorama_4k.png \
  --output-dir /path/to/public/panoramas/obj_250_250_example/default/approach/worldgen \
  --public-url-prefix /panoramas/obj_250_250_example/default/approach/worldgen \
  --artifact-type splat
```

The CLI writes:

- `splat.ply` or `mesh.glb`
- `manifest.json`

The manifest contains `objectId`, `stateId`, `sceneId`, source panorama paths,
viewer entry URL, WorldGen options, and input dimensions.

## ElixirQuest rules

- Input panorama must be equirectangular 2:1.
- 4K panorama is the primary source.
- 2K preview/downscale is produced by ElixirQuest before or after this step,
  not by WorldGen.
- WorldGen failure must not block gameplay when the source panorama exists:
  ElixirQuest can still render the equirectangular panorama on a sphere.
