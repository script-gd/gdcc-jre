# GDCC JRE 1.0.1

This release adds native **macOS x64** and **Windows ARM64** builds and verifies
**Ubuntu 20.04 and later** compatibility for both Linux architectures.

| Platform | x64 | ARM64 |
| --- | --- | --- |
| Linux | `linux-x64.tar.gz` | `linux-aarch64.tar.gz` |
| macOS | `macos-x64.tar.gz` | `macos-aarch64.tar.gz` |
| Windows | `windows-x64.zip` | `windows-aarch64.zip` |

Choose the file beginning with `gdcc-jre-1.0.1-` and ending in the suffix above.
Extract it and run `jre/bin/java` (`java.exe` on Windows). The gdcc application
is distributed separately.

## Compatibility and verification

- Both Linux archives run the Java probe on Ubuntu 24.04 and in a native
  Ubuntu 20.04 container. CI rejects any ELF dependency on glibc symbols
  newer than 2.31. The highest version observed in both images was 2.17.
- Windows ARM64 uses BellSoft Liberica OpenJDK 25.0.2+12. The other five
  builds use Eclipse Temurin OpenJDK 25.0.2+10.
- Each archive is tested after extraction to a path containing spaces.
  The probe compares JavaBeans, FreeMarker 2.3.34, Swing tree types, XML,
  logging, HTTP loopback and an FFM native call against the full JDK.

The image retains 230 classes in a reduced `java.desktop` alongside `java.base`,
`java.logging`, `java.xml` and `jdk.httpserver`. GUI, GUI property editors and
bean persistence are outside the supported scope. This modified runtime has no
TCK certification or vendor support. The JDK versions are pinned for
reproducibility. Review current Java security updates before production use.

`SHA256SUMS` covers the six binaries and both upstream source archives.
Each binary includes notices, a class list, the reduced module descriptor and
build provenance. The build scripts and instructions are at tag `1.0.1`.
