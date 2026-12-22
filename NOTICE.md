# NOTICE

This repository builds and distributes a modified OpenJDK runtime image derived
from Eclipse Temurin OpenJDK 25 (`25.0.2+10`) or, on Windows ARM64, BellSoft
Liberica JDK 25 (`25.0.2+12`). This file summarizes the
modifications and the applicable notices. It is not a legal opinion and makes no
guarantee of legal fitness.

## Licensing

- Upstream OpenJDK, including the original `java.desktop` module, is licensed
  under the GNU General Public License, version 2, with the Classpath Exception.
  The full text is in `LICENSE`.
- The scripts, the custom module descriptor, the CI definitions and the
  documentation in this repository are licensed under the same terms:
  SPDX-License-Identifier: `GPL-2.0-only WITH Classpath-exception-2.0`.
- Upstream copyright and license notices are preserved. Do not remove them.

## Modifications to java.desktop

Modification date: 2026-10-16. Build scripts and the replacement descriptor are
maintained by the script-gd project, separately from the upstream vendor.

The runtime is a pruned build of `java.desktop`. From the original module only
the following are retained, 230 classes in total:

- `java/beans/**` - 151 classes
- `com/sun/beans/**` - 76 classes
- `javax/swing/SwingContainer.class`
- `javax/swing/tree/TreeNode.class`
- `javax/swing/tree/TreePath.class`

A custom module descriptor replaces the original one:

```java
module java.desktop {
    requires java.base;

    exports java.beans;
    exports java.beans.beancontext;
    exports javax.swing.tree;
}
```

The module keeps the name `java.desktop`. The original descriptor's
`java.prefs`, `java.datatransfer` and other requirements are not part of the
pruned descriptor.

The `java.base` module's `ModuleHashes` attribute binds it to the original
`java.desktop` contents. To let `jlink` accept the rebuilt module, that attribute
is stripped from a staged working copy of `java.base`; the installed JDK and the
upstream `java.base` module are left untouched. This working-copy edit is the
real maintenance cost of this runtime and should not be described as a stock
`jlink` invocation.

## Modules

The linked runtime contains exactly:

```text
java.base,java.desktop,java.logging,java.xml,jdk.httpserver
```

## No GUI, no TCK, no vendor support

- The rebuilt `java.desktop` contains no AWT/Swing GUI implementation and no
  native graphics, font, image or sound libraries.
- This is a custom OpenJDK image. It has not been validated against the Java SE
  Compatibility Kit (TCK) and is not a vendor-supported Java runtime.
- Classes retained from the original module may still reference AWT, applet or
  Swing types that are absent here. Those code paths are outside the tested
  scope and may fail.

## No branding changes

No Java, OpenJDK, Oracle, Eclipse or Adoptium branding is added, removed or
altered by this build. The module name remains `java.desktop`. Product names and
trademarks belong to their respective owners.

## Corresponding source

The complete corresponding source for the upstream runtime, and the scripts,
descriptor and instructions needed to reproduce the modified image, are
available as follows:

- Eclipse Temurin (Linux, macOS and Windows x64):
  https://github.com/adoptium/temurin25-binaries/releases/tag/jdk-25.0.2%2B10
  `OpenJDK25U-jdk-sources_25.0.2_10.tar.gz`
  (SHA-256 `4f2df6cdf3870adb23ca71d162dec9238e71834785c81cbd393579aa18cdd045`)
- BellSoft Liberica (Windows ARM64):
  https://github.com/bell-sw/Liberica/releases/tag/25.0.2%2B12
  `bellsoft-jdk25.0.2+12-src.tar.gz`
  (SHA-256 `a9d26c39cfcf70a370565d9338ad5b6385045332a492938ee7e5eb633ea09c6b`)
- This repository at the matching release tag, together with
  `scripts/build.py`, `scripts/package.py` and the module descriptor.

No warranty or legal guarantee beyond the terms in `LICENSE` is provided.
