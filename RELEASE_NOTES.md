# GDCC JRE 1.0.0

Initial standalone release of the JavaBeans-only `java.desktop` runtime.

- Based on Eclipse Temurin OpenJDK **25.0.2+10**, HotSpot.
- Native builds for **Windows x64, Linux x64, Linux aarch64, macOS aarch64**.
- Retains 230 JavaBeans/support classes in a reduced `java.desktop` module.
- Includes `java.base`, `java.desktop`, `java.logging`, `java.xml`, `jdk.httpserver`.
- No launcher renaming, icon replacement, or runtime branding changes.
- Each archive is extracted to a path with spaces and verified on its native OS.
- Tests exercise JavaBeans, original FreeMarker 2.3.34, Swing tree types, XML,
  logging, HTTP loopback, and an FFM native downcall; compare with the full JDK.

Extract the platform archive and use `<extracted-directory>/jre/bin/java`
(`java.exe` on Windows). The gdcc application is not included.

`SHA256SUMS` covers the four binary archives and the matching upstream source
archive. Repository sources and build instructions are available at tag `1.0.0`.
Each binary includes upstream legal notices, modification notices, the reduced
descriptor, a class list, and build provenance.

This is a **modified, subset runtime**, not a full `java.desktop` replacement or
a TCK-certified/vendor-supported Java SE distribution. GUI, GUI property editors,
and bean persistence paths are outside its supported scope. Linux is tested on
Ubuntu 24.04; broader compatibility is not claimed.

The distribution version `1.0.0` is independent of the Java version. The pinned
JDK is the research baseline, not a recommendation to defer security updates.
