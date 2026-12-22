#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only WITH Classpath-exception-2.0
"""Collect six verified CI packages and the pinned upstream sources for a release."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import build
from package import PLATFORMS, archive_name, validate_version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--version", required=True, type=validate_version)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise RuntimeError("release output must not already exist")
    expected = {archive_name(args.version, platform) for platform in PLATFORMS.values()}
    found = {}
    for manifest in args.artifacts.rglob(f"gdcc-jre-{args.version}-*.json"):
        result = json.loads(manifest.read_text(encoding="utf-8"))
        name = result["archive"]
        if name not in expected or name in found:
            raise RuntimeError(f"unexpected/duplicate archive manifest: {name}")
        platform = result["platform"]
        upstream = build.distribution(platform)
        if (platform not in PLATFORMS or PLATFORMS[platform] != result["asset_platform"]
                or name != archive_name(args.version, PLATFORMS[platform])):
            raise RuntimeError(f"archive name does not match manifest platform: {name}")
        if platform.startswith("linux-"):
            glibc = tuple(map(int, result["verification"]["max_glibc_required"].split(".")))
            if glibc > build.MAX_GLIBC or result["relocated_runtime_smoke"]["ubuntu_20_04"] is not True:
                raise RuntimeError(f"failed Ubuntu 20.04 verification in {manifest}")
        if (result["version"] != args.version or result["jdk_implementor"] != upstream.implementor
                or result["jdk_version"] != upstream.release
                or result["verification"]["modules"] != sorted(build.LINK_MODULES)
                or result["verification"]["java_desktop_class_count"] != build.EXPECTED_DESKTOP_CLASS_COUNT
                or not result["relocated_runtime_smoke"]["baseline_equal"]):
            raise RuntimeError(f"failed package verification in {manifest}")
        archive = manifest.parent / name
        if archive.stat().st_size != result["bytes"] or build.digest(archive) != result["sha256"]:
            raise RuntimeError(f"archive does not match manifest: {archive}")
        found[name] = (archive, result["sha256"])
    if set(found) != expected:
        raise RuntimeError(f"missing platform packages: {sorted(expected - set(found))}")
    args.output.mkdir(parents=True)
    lines = []
    for name, (archive, sha256) in sorted(found.items()):
        shutil.copy2(archive, args.output / name)
        lines.append(f"{sha256}  {name}")
    for upstream in sorted({build.distribution(platform) for platform in PLATFORMS}):
        source = build.download_verified(upstream, upstream.source, upstream.source_sha256, args.output)
        lines.append(f"{build.digest(source)}  {source.name}")
    (args.output / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("RELEASE_ASSETS_PASS::" + args.version, flush=True)


if __name__ == "__main__":
    main()
