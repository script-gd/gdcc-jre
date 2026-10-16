// SPDX-License-Identifier: GPL-2.0-only WITH Classpath-exception-2.0
import com.sun.net.httpserver.HttpServer;
import freemarker.template.Configuration;
import freemarker.template.Template;
import freemarker.template.TemplateExceptionHandler;
import java.beans.Introspector;
import java.io.StringReader;
import java.io.StringWriter;
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.ValueLayout;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Map;
import java.util.logging.Logger;
import javax.swing.tree.TreePath;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;

/** Exercises the runtime's retained modules and unmodified FreeMarker. */
public final class RuntimeSmoke {
    public static final class Bean {
        public String getURL() { return "gdcc"; }
        public boolean isReady() { return true; }
        public String getItem(int index) { return "i" + index; }
        public String call(int value) { return "n" + value; }
        public String call(String value) { return "s" + value; }
    }

    public static void main(String[] args) throws Throwable {
        var info = Introspector.getBeanInfo(Bean.class);
        if (info.getBeanDescriptor().getBeanClass() != Bean.class) {
            throw new AssertionError("BeanDescriptor");
        }
        var cfg = new Configuration(Configuration.VERSION_2_3_34);
        cfg.setLocale(Locale.ROOT);
        cfg.setTemplateExceptionHandler(TemplateExceptionHandler.RETHROW_HANDLER);
        cfg.setLogTemplateExceptions(false);
        cfg.setSetting("object_wrapper", "DefaultObjectWrapper(2.3.34, exposeFields=true)");
        var template = new Template("smoke", new StringReader(
                "${b.URL}|${b.ready?c}|${b.item[1]}|${b.call(3)}|${b.call('x')}"), cfg);
        var output = new StringWriter();
        template.process(Map.of("b", new Bean()), output);
        if (!"gdcc|true|i1|n3|sx".equals(output.toString())) {
            throw new AssertionError(output.toString());
        }
        if (new TreePath(new Object[]{"root", "leaf"}).getPathCount() != 2) {
            throw new AssertionError("TreePath");
        }
        var xml = DocumentBuilderFactory.newInstance().newDocumentBuilder()
                .parse(new InputSource(new StringReader("<gdcc/>")));
        if (!"gdcc".equals(xml.getDocumentElement().getTagName())
                || !"gdcc".equals(Logger.getLogger("gdcc").getName())) {
            throw new AssertionError("XML/logging");
        }
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/ping", exchange -> {
            byte[] response = "pong".getBytes(StandardCharsets.UTF_8);
            try (exchange) {
                exchange.sendResponseHeaders(200, response.length);
                exchange.getResponseBody().write(response);
            }
        });
        try {
            server.start();
            var connection = new URI("http://127.0.0.1:" + server.getAddress().getPort() + "/ping")
                    .toURL().openConnection();
            connection.setConnectTimeout(5000);
            connection.setReadTimeout(5000);
            try (var response = connection.getInputStream()) {
                if (!"pong".equals(new String(response.readAllBytes(), StandardCharsets.UTF_8))) {
                    throw new AssertionError("HTTP ping");
                }
            }
        } finally {
            server.stop(0);
        }
        var linker = Linker.nativeLinker();
        var strlen = linker.downcallHandle(linker.defaultLookup().find("strlen").orElseThrow(),
                FunctionDescriptor.of(ValueLayout.JAVA_LONG, ValueLayout.ADDRESS));
        try (var arena = Arena.ofConfined()) {
            long length = (long) strlen.invokeExact(arena.allocateFrom("gdcc"));
            if (length != 4) {
                throw new AssertionError("FFM strlen: " + length);
            }
        }
        System.out.println("RUNTIME_SMOKE_PASS beans freemarker tree xml logging http ffm");
    }
}
