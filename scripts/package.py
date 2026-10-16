#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only WITH Classpath-exception-2.0
"""Package and test a relocated runtime without changing its launcher or branding."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile

import build

PLATFORMS = {
    "windows-x86_64": "windows-x64",
    "linux-x86_64": "linux-x64",
    "linux-aarch64": "linux-aarch64",
    "macos-aarch64": "macos-aarch64",
}
FREEMARKER_URL = "https://repo.maven.apache.org/maven2/org/freemarker/freemarker/2.3.34/freemarker-2.3.34.jar"
FREEMARKER_SHA256 = "9a9fb91cd64199232eb1ca9766148a5d30ef8944be5fac051018f96c70c8f6a3"
JAVA_FLAGS = ["--enable-native-access=ALL-UNNAMED", "--illegal-native-access=deny"]


def validate_version(version: str) -> str:
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version):
        raise ValueError("version must be a plain MAJOR.MINOR.PATCH, for example 1.0.0")
    return version


def runtime_smoke(jdk: Path, image: Path, work: Path) -> dict:
    jar = work / "freemarker-2.3.34.jar"
    request = urllib.request.Request(FREEMARKER_URL, headers={"User-Agent": "gdcc-jre/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response, jar.open("wb") as target:
        shutil.copyfileobj(response, target)
    if build.digest(jar) != FREEMARKER_SHA256:
        raise RuntimeError("FreeMarker SHA-256 mismatch")
    classes = work / "runtime-smoke-classes"
    build.run([build.tool(jdk, "javac"), "-cp", jar, "-d", classes,
               build.ROOT / "probes" / "RuntimeSmoke.java"])
    classpath = os.pathsep.join([str(classes), str(jar)])
    outputs = []
    for runtime in (jdk, image):
        result = build.run([build.tool(runtime, "java"), *JAVA_FLAGS, "-cp", classpath, "RuntimeSmoke"],
                           timeout=60)
        markers = [line for line in result.stdout.splitlines() if line.startswith("RUNTIME_SMOKE_PASS ")]
        if len(markers) != 1:
            raise RuntimeError(f"missing runtime smoke marker for {runtime}")
        outputs.append(markers[0])
    if outputs[0] != outputs[1]:
        raise RuntimeError("relocated runtime output differs from upstream JDK")
    return {"result": outputs[1], "freemarker_url": FREEMARKER_URL,
            "freemarker_sha256": FREEMARKER_SHA256, "baseline_equal": True}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--version", required=True, type=validate_version)
    parser.add_argument("--output", type=Path, default=build.ROOT / "dist")
    parser.add_argument("--jdk", default=os.environ.get("JAVA_HOME"))
    args = parser.parse_args()
    if not args.jdk:
        parser.error("--jdk or JAVA_HOME is required for relocated archive verification")
    jdk = Path(args.jdk).resolve()
    build.pinned_java_version(jdk)
    source = args.build_dir.resolve()
    provenance = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    platform = build.platform_key()
    if provenance["platform"] != platform:
        raise RuntimeError("build platform does not match this native host")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    name = f"gdcc-jre-{args.version}-{PLATFORMS[platform]}"
    suffix = ".zip" if os.name == "nt" else ".tar.gz"
    archive = output / (name + suffix)
    manifest = output / (name + ".json")
    if archive.exists() or manifest.exists():
        raise RuntimeError(f"refusing to overwrite existing package: {name}")
    # Verify the actual extracted archive, including executable bits and legal symlinks.
    with tempfile.TemporaryDirectory(prefix="gdcc-jre package ", dir=source) as temporary:
        work = Path(temporary)
        candidate = work / archive.name
        staged = work / "stage" / name
        shutil.copytree(source / "jre", staged / "jre", symlinks=True)
        for filename in ("LICENSE", "NOTICE.md", "README.md"):
            shutil.copy2(build.ROOT / filename, staged / filename)
        shutil.copy2(source / "provenance.json", staged / "provenance.json")
        shutil.copytree(source / "audit", staged / "audit")
        shutil.copy2(build.MODULE_INFO, staged / "audit" / "module-info.java")
        if os.name == "nt":
            with zipfile.ZipFile(candidate, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
                for path in sorted(staged.rglob("*")):
                    if path.is_file():
                        bundle.write(path, path.relative_to(staged.parent).as_posix())
        else:
            with tarfile.open(candidate, "w:gz", compresslevel=6) as bundle:
                bundle.add(staged, arcname=name)
        relocated = work / "relocated with spaces"
        build.extract_archive(candidate, relocated)
        image = relocated / name / "jre"
        expected = set((source / "audit" / "java_desktop_classes.txt").read_text(encoding="utf-8").splitlines())
        verification = build.verify(jdk, image, expected)
        smoke = runtime_smoke(jdk, image, work)
        shutil.copy2(candidate, archive)
    result = {
        "version": args.version, "platform": platform, "asset_platform": PLATFORMS[platform],
        "archive": archive.name, "bytes": archive.stat().st_size, "sha256": build.digest(archive),
        "temurin_release": build.PINNED_RELEASE, "verification": verification,
        "relocated_runtime_smoke": smoke,
    }
    manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    checksums = output / "SHA256SUMS"
    previous = checksums.read_text(encoding="utf-8") if checksums.exists() else ""
    checksums.write_text(previous + f"{result['sha256']}  {archive.name}\n", encoding="utf-8")
    print("PACKAGE_PASS::" + archive.name, flush=True)


if __name__ == "__main__":
    main()
