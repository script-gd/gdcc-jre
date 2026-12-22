# gdcc-jre

Standalone, reproducible build of a pruned JavaBeans-only `java.desktop` runtime
for the gdcc toolchain, plus the packaging and release tooling that publishes it.

This repository is an extraction of the `beans-module` route described in the
earlier research in `script-gd/probe-env` (see `DESKTOP_FREE_REPORT.md` there).
Only that single route is included: rebuild the JDK's `java.desktop` module down
to the JavaBeans classes gdcc needs, then link a small runtime with `jlink`.

The gdcc application and its dependencies are **not** part of this repository.
This repository only produces a runtime image that an application can be started
with.

## Baseline

- OpenJDK 25.0.2 (HotSpot) on six native targets. Five use Eclipse Temurin
  `25.0.2+10` with the matching JMODs. Windows ARM64 uses BellSoft Liberica
  Standard JDK `25.0.2+12` because this Temurin release has no Windows ARM64 build.
- The build verifies the SHA-256 of each JMOD archive or, for Windows ARM64,
  the complete JDK ZIP containing the tools and JMODs.
- Linked modules: `java.base`, `java.desktop`, `java.logging`, `java.xml`,
  `jdk.httpserver`.
- The rebuilt `java.desktop` keeps its original module name but contains only
  230 classes:
  - `java/beans/**` (151 classes)
  - `com/sun/beans/**` (76 classes)
  - `javax/swing/SwingContainer.class`
  - `javax/swing/tree/TreeNode.class`
  - `javax/swing/tree/TreePath.class`

The module name is kept on purpose: `java.base` grants internal package access
and a built-in class loader mapping to `java.desktop`, and `java.beans` packages
cannot be defined by the application class loader. A differently named module is
rejected at boot with `prohibited package name`. The build runs a negative test
that asserts this failure.

## Supported and tested

- JavaBeans introspection through `java.beans.Introspector` and the
  `com.sun.beans` implementation, as used by FreeMarker's object wrapper.
- The Swing tree types referenced by FreeMarker core signatures and interfaces
  (`javax.swing.tree.TreeNode`, `javax.swing.tree.TreePath`), and the
  `javax.swing.SwingContainer` annotation read by `java.beans.BeanDescriptor`.
- A `jlink`ed runtime containing exactly the five modules listed above.

The earlier research on `script-gd/probe-env` validated this route for gdcc,
including a generated C source comparison. That comparison has **not** been
rerun in this repository yet. Do not assume it has.

## Not supported / not claimed

- Full AWT/Swing GUI. There is no GUI toolkit, no display or headless AWT, and
  no native graphics libraries (font manager, freetype, image or sound natives,
  and so on).
- JavaBeans features that reach into GUI code: icon and image property editors,
  GUI `PropertyEditor`s, `Customizer`s, the bean context GUI bridge, and XML
  bean persistence delegates. Calls that hit these paths may fail.
- The full `java.desktop` API surface. The kept classes are a subset, not a
  drop-in replacement for the whole module.
- Java SE compliance. This is a custom OpenJDK image; it has not been tested
  with the TCK and is not vendor-supported.
- Any guarantee beyond the tested platform matrix below.

## Build

The build script is `scripts/build.py` (a standalone extraction of
`beans-runtime.py` from the research repository):

Use Python **3.12 or later** on the target OS and CPU. The scripts download
inputs from GitHub and the test JAR from Maven Central. There are no third-party
Python dependencies. Linux builds need GNU `readelf` (binutils).

On all targets except Windows ARM64, set `JAVA_HOME` to Temurin `25.0.2+10`
or supply `--jdk` to both build and package commands. CI uses
`actions/setup-java` with `java-version: '25.0.2+10.0.LTS'`.
On Windows ARM64 the build extracts the pinned Liberica JDK to
`<out>/jdk` and the packaging step reuses it automatically.

```sh
python3 scripts/build.py --out build/local --negative-test
```

- `--out` must point to a new directory.
- `--negative-test` additionally builds a differently named module and asserts
  that the boot layer refuses it.

Outputs under `--out`:

```text
build/local/jre/            linked runtime image
build/local/provenance.json inputs, hashes, modules, verification results
build/local/audit/          pruned descriptor, class list, negative-test log
build/local/original/       unmodified java.desktop.jmod and its descriptor
```

## Package

The packaging script is `scripts/package.py`:

```sh
python3 scripts/package.py --build-dir build/local --version 1.0.1 --output dist
```

- `--build-dir` points at the directory produced by `scripts/build.py`.
- `--version` is the distribution version used in the archive names.
- On Linux, add `--test-ubuntu-20-04` to repeat the extracted runtime test
  inside a native `ubuntu:20.04` Docker container. CI requires this for release.
- Output archives and `SHA256SUMS` are written under `--output`.
- Before publishing a package, it is extracted into a path containing spaces.
  Its module/class set is checked, and the original FreeMarker 2.3.34, JavaBeans,
  Swing tree types, XML, logging, HTTP loopback and an FFM native downcall are
  exercised against both the relocated image and the full JDK. The test-only
  FreeMarker JAR is SHA-256 pinned and is not included in the runtime package.
  On a rate limit or server error the script uses the Google Cloud mirror of
  Maven Central and verifies the same digest.

## CI and releases

CI builds each platform on a native GitHub-hosted runner (no cross-compilation),
then packages and uploads the artifacts:

| Platform | Runner | Archive |
| --- | --- | --- |
| windows-x64 | windows-2025 | `gdcc-jre-<v>-windows-x64.zip` |
| windows-aarch64 | windows-11-arm | `gdcc-jre-<v>-windows-aarch64.zip` |
| linux-x64 | ubuntu-24.04 | `gdcc-jre-<v>-linux-x64.tar.gz` |
| linux-aarch64 | ubuntu-24.04-arm | `gdcc-jre-<v>-linux-aarch64.tar.gz` |
| macos-x64 | macos-15-intel | `gdcc-jre-<v>-macos-x64.tar.gz` |
| macos-aarch64 | macos-15 | `gdcc-jre-<v>-macos-aarch64.tar.gz` |

For release `1.0.1`, replace `<v>` with `1.0.1`. The distribution version is
independent of the Java version. The release also includes both source archives
listed below and `SHA256SUMS` covering all eight archives.

Pull requests, manual runs and ordinary pushes to main only build and test.
To publish, push a plain `MAJOR.MINOR.PATCH` tag or push a commit to main whose
entire message is `release: 1.0.1` (use the current workflow version). The latter
creates the tag at the tested commit. Both paths require all six builds to pass,
then recheck package metadata, archive hashes and matching upstream sources
before publication. Inputs are pinned but archive and JMOD timestamps may vary.

POSIX platforms use `.tar.gz` to preserve the executable bit and symlinks (for
example the macOS `legal/` notices); Windows uses `.zip`.

## Runtime use

Extract the archive for the target platform. The runtime is under `jre/`, and
`jre/bin/java` is the entry point. The image contains no `javac`.

If the application uses the Foreign Function & Memory API (FFM) or other native
access, start it with:

```text
--enable-native-access=ALL-UNNAMED --illegal-native-access=deny
```

These options are only relevant when the application performs native access;
the runtime image itself does not require them.

## Platform caveats

- Both Linux builds target Ubuntu 20.04 and later. The native code comes
  from the upstream JMODs. The build checks every ELF file with `readelf`
  and rejects GLIBC symbol requirements above 2.31. The highest required
  version is recorded in `provenance.json`. CI runs the same Java probe on
  Ubuntu 24.04 and in an Ubuntu 20.04 user space on the runner's kernel.
- Both Windows builds use native runners. ARM64 targets use native ARM64
  toolchains on all three operating systems.

## Corresponding source

The release includes the following upstream archives with pinned SHA-256 values.

- [Eclipse Temurin 25.0.2+10](https://github.com/adoptium/temurin25-binaries/releases/tag/jdk-25.0.2%2B10)
  for Linux, macOS and Windows x64, `OpenJDK25U-jdk-sources_25.0.2_10.tar.gz`
  (`4f2df6cdf3870adb23ca71d162dec9238e71834785c81cbd393579aa18cdd045`).
- [BellSoft Liberica 25.0.2+12](https://github.com/bell-sw/Liberica/releases/tag/25.0.2%2B12)
  for Windows ARM64, `bellsoft-jdk25.0.2+12-src.tar.gz`
  (`a9d26c39cfcf70a370565d9338ad5b6385045332a492938ee7e5eb633ea09c6b`).
- The scripts, module descriptor and exact steps needed to reproduce the
  modified runtime are in this repository under the matching release tag.

The pinned Java 25.0.2 builds provide a reproducibility baseline for this research, not a
recommendation to stay on an old security update. Move to a maintained Java 25
patch level and re-validate before production use.

## License

See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). Upstream OpenJDK and this
repository's own scripts and descriptor are provided under the GNU General
Public License, version 2, with the Classpath Exception.
