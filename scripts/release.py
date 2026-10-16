#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only WITH Classpath-exception-2.0
"""Collect four verified CI packages and the pinned upstream source for a release."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import build
from package import PLATFORMS, validate_version

SOURCE_ASSET = "OpenJDK25U-jdk-sources_25.0.2_10.tar.gz"
SOURCE_SHA256 = "4f2df6cdf3870adb23ca71d162dec9238e71834785c81cbd393579aa18cdd045"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--version", required=True, type=validate_version)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise RuntimeError("release output must not already exist")
    expected = {
        f"gdcc-jre-{args.version}-{platform}" + (".zip" if platform == "windows-x64" else ".tar.gz")
        for platform in PLATFORMS.values()
    }
    found = {}
    for manifest in args.artifacts.rglob(f"gdcc-jre-{args.version}-*.json"):
        result = json.loads(manifest.read_text(encoding="utf-8"))
        name = result["archive"]
        if name not in expected or name in found:
            raise RuntimeError(f"unexpected/duplicate archive manifest: {name}")
        suffix = ".zip" if result["asset_platform"] == "windows-x64" else ".tar.gz"
        if name != f"gdcc-jre-{args.version}-{result['asset_platform']}{suffix}":
            raise RuntimeError(f"archive name does not match manifest platform: {name}")
        if (result["version"] != args.version or result["temurin_release"] != build.PINNED_RELEASE
                or PLATFORMS.get(result["platform"]) != result["asset_platform"]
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
    source = build.download_verified(SOURCE_ASSET, SOURCE_SHA256, args.output)
    lines.append(f"{build.digest(source)}  {source.name}")
    (args.output / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("RELEASE_ASSETS_PASS::" + args.version, flush=True)


if __name__ == "__main__":
    main()
