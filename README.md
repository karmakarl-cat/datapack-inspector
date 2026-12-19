# Datapack Inspector

Check an unpacked Minecraft Java Edition 1.21.11 data pack before deploying it. The CLI validates the root metadata, resource path names, JSON syntax, singular directory naming, and required references from function tags to resources in the pack's namespaces.

## Usage

Requires Python 3.12 or later. Run from this repository:

~~~sh
python -m datapack_inspector path/to/datapack
python -m unittest -v
~~~

Exit status 0 indicates a clean report. Exit status 1 reports findings. Each report path is relative to the data pack root.

The target data pack format is 94.1. Supply a directory with pack.mcmeta and data at its root. The inspector reports linked entries and skips them. It checks JSON files up to 2 MiB. Resources from other namespaces and optional references can resolve in other packs. Use in-game validation for command syntax and pack overlays.

[Minecraft Java Edition 1.21.11 release notes](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-11)
