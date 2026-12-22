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
import urllib.error
import urllib.request
import zipfile

import build

PLATFORMS = {key: key.replace("-x86_64", "-x64") for key in build.JMOD_ASSETS}
FREEMARKER_PATH = "/maven2/org/freemarker/freemarker/2.3.34/freemarker-2.3.34.jar"
MAVEN_CENTRAL = "https://repo.maven.apache.org"
MAVEN_MIRROR = "https://maven-central.storage-download.googleapis.com"
FREEMARKER_SHA256 = "9a9fb91cd64199232eb1ca9766148a5d30ef8944be5fac051018f96c70c8f6a3"
JAVA_FLAGS = ["--enable-native-access=ALL-UNNAMED", "--illegal-native-access=deny"]


def validate_version(version: str) -> str:
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version):
        raise ValueError("version must be a plain MAJOR.MINOR.PATCH, for example 1.0.1")
    return version


def archive_name(version: str, platform: str) -> str:
    suffix = ".zip" if platform.startswith("windows-") else ".tar.gz"
    return f"gdcc-jre-{version}-{platform}{suffix}"


def download_freemarker(jar: Path) -> str:
    def fetch(url):
        request = urllib.request.Request(url, headers={"User-Agent": "gdcc-jre/1.0"})
        return urllib.request.urlopen(request, timeout=120)

    url = MAVEN_CENTRAL + FREEMARKER_PATH
    try:
        response = fetch(url)
    except urllib.error.HTTPError as error:
        if error.code != 429 and error.code < 500:
            raise
        print(f"Maven Central returned {error.code}, trying its Google Cloud mirror", flush=True)
        url = MAVEN_MIRROR + FREEMARKER_PATH
        response = fetch(url)
    with response, jar.open("wb") as target:
        shutil.copyfileobj(response, target)
    if build.digest(jar) != FREEMARKER_SHA256:
        raise RuntimeError("FreeMarker SHA-256 mismatch")
    return url


def runtime_smoke(jdk: Path, image: Path, work: Path, test_ubuntu: bool) -> dict:
    jar = work / "freemarker-2.3.34.jar"
    freemarker_url = download_freemarker(jar)
    classes = work / "runtime-smoke-classes"
    build.run([build.tool(jdk, "javac"), "-cp", jar, "-d", classes,
               build.ROOT / "probes" / "RuntimeSmoke.java"])
    classpath = os.pathsep.join([str(classes), str(jar)])
    commands = [[build.tool(runtime, "java"), *JAVA_FLAGS, "-cp", classpath, "RuntimeSmoke"]
                for runtime in (jdk, image)]
    if test_ubuntu:
        # Mount the actual extracted archive and the same compiled probe read-only.
        commands.append(["docker", "run", "--rm", "--network=none", "-v", f"{work}:/test:ro",
                         "-w", "/test", "ubuntu:20.04", build.tool(image, "java").relative_to(work),
                         *JAVA_FLAGS, "-cp", f"{classes.name}:{jar.name}", "RuntimeSmoke"])
    outputs = []
    for command in commands:
        result = build.run(command, timeout=180)
        markers = [line for line in result.stdout.splitlines() if line.startswith("RUNTIME_SMOKE_PASS ")]
        if len(markers) != 1:
            raise RuntimeError(f"missing runtime smoke marker for {command[0]}")
        outputs.append(markers[0])
    if len(set(outputs)) != 1:
        raise RuntimeError("relocated runtime output differs from upstream JDK")
    return {"result": outputs[1], "freemarker_url": freemarker_url,
            "freemarker_sha256": FREEMARKER_SHA256, "baseline_equal": True,
            "ubuntu_20_04": test_ubuntu}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--version", required=True, type=validate_version)
    parser.add_argument("--output", type=Path, default=build.ROOT / "dist")
    parser.add_argument("--jdk")
    parser.add_argument("--test-ubuntu-20-04", action="store_true",
                        help="repeat the relocated smoke test in Docker on Linux")
    args = parser.parse_args()
    source = args.build_dir.resolve()
    platform = build.platform_key()
    if args.test_ubuntu_20_04 and not platform.startswith("linux-"):
        parser.error("--test-ubuntu-20-04 requires Linux")
    jdk = build.jdk_path(source, args.jdk)
    build.pinned_java_version(jdk)
    provenance = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    if provenance["platform"] != platform:
        raise RuntimeError("build platform does not match this native host")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    name = f"gdcc-jre-{args.version}-{PLATFORMS[platform]}"
    archive = output / archive_name(args.version, PLATFORMS[platform])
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
        if archive.suffix == ".zip":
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
        smoke = runtime_smoke(jdk, image, work, args.test_ubuntu_20_04)
        shutil.copy2(candidate, archive)
    result = {
        "version": args.version, "platform": platform, "asset_platform": PLATFORMS[platform],
        "archive": archive.name, "bytes": archive.stat().st_size, "sha256": build.digest(archive),
        "jdk_implementor": provenance["jdk_implementor"], "jdk_version": provenance["jdk_version"],
        "verification": verification,
        "relocated_runtime_smoke": smoke,
    }
    manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    checksums = output / "SHA256SUMS"
    previous = checksums.read_text(encoding="utf-8") if checksums.exists() else ""
    checksums.write_text(previous + f"{result['sha256']}  {archive.name}\n", encoding="utf-8")
    print("PACKAGE_PASS::" + archive.name, flush=True)


if __name__ == "__main__":
    main()
