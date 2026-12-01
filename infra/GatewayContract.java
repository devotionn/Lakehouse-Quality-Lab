import java.sql.*;
import java.util.Locale;
import java.util.concurrent.*;
import org.apache.kyuubi.jdbc.hive.KyuubiStatement;

/** JDBC acceptance client. No Spark classes or local query execution. */
class GatewayContract {
    static final String URL = "jdbc:kyuubi://127.0.0.1:11009/default";
    static final String SLOW = "SELECT sum(sin(id)) FROM range(0, 2000000000, 1, 4)";

    static void require(boolean value, String description) {
        if (!value) throw new AssertionError(description);
        System.out.println("PASS " + description);
    }

    static Connection open() throws SQLException {
        return DriverManager.getConnection(URL, "lab-client", "local");
    }

    static String scalar(Connection c, String sql, int column) throws SQLException {
        try (Statement s = c.createStatement(); ResultSet r = s.executeQuery(sql)) {
            if (!r.next()) throw new AssertionError("Empty result");
            return r.getString(column);
        }
    }

    static long[] totals(Connection c) throws SQLException {
        try (Statement s = c.createStatement();
             ResultSet r = s.executeQuery("SELECT count(*),sum(amount_cents) FROM lab.ods.orders")) {
            if (!r.next()) throw new AssertionError("Empty result");
            return new long[]{r.getLong(1), r.getLong(2)};
        }
    }

    static void verifyTotals(Connection c, long n, long cents) throws SQLException {
        long[] actual = totals(c);
        require(actual[0] == n && actual[1] == cents, "Iceberg count and gross cents");
    }

    static void requireFailure(Statement s, String word) throws SQLException {
        try {
            s.getUpdateCount();
            throw new AssertionError("Expected server " + word);
        } catch (SQLException e) {
            String message = e.toString().toLowerCase(Locale.ROOT);
            require(message.contains(word) || (word.equals("timeout") && message.contains("timed out")),
                    "Server reported " + word + ": " + e.getSQLState());
        }
    }

    public static void main(String[] args) throws Exception {
        Class.forName("org.apache.kyuubi.jdbc.KyuubiDriver");
        long n = Long.parseLong(args[0]), cents = Long.parseLong(args[1]);
        String oldApp;
        try (Connection first = open(); Connection second = open()) {
            require(scalar(first, "SELECT version()", 1).startsWith("4.0.1"), "Spark SQL version 4.0.1");
            oldApp = scalar(first, "SET spark.app.id", 2);
            String secondApp = scalar(second, "SET spark.app.id", 2);
            require(oldApp.startsWith("local-") && !oldApp.equals(secondApp), "Separate Spark engines");
            try (Statement s = first.createStatement()) {
                s.execute("CREATE TEMP VIEW gateway_private_view AS SELECT 42 id");
            }
            require(scalar(first, "SELECT id FROM gateway_private_view", 1).equals("42"), "Session-local view");
            try {
                scalar(second, "SELECT id FROM gateway_private_view", 1);
                throw new AssertionError("Temporary view leaked");
            } catch (SQLException e) {
                require(e.toString().contains("TABLE_OR_VIEW_NOT_FOUND"), "View absent from independent session");
            }
            ExecutorService pool = Executors.newFixedThreadPool(2);
            try {
                Future<long[]> a = pool.submit(() -> totals(first));
                Future<long[]> b = pool.submit(() -> totals(second));
                for (Future<long[]> future : java.util.List.of(a,b)) {
                    long[] actual = future.get(90,TimeUnit.SECONDS);
                    require(actual[0]==n && actual[1]==cents, "Concurrent Iceberg query");
                }
            } finally { pool.shutdownNow(); }
            try (KyuubiStatement s = (KyuubiStatement) first.createStatement()) {
                s.executeAsync(SLOW);
                s.cancel();
                requireFailure(s,"cancel");
            }
            try (Statement s = second.createStatement()) {
                s.setQueryTimeout(1);
                try {
                    s.executeQuery(SLOW);
                    throw new AssertionError("Expected query timeout");
                } catch (SQLException e) {
                    String message = e.toString().toLowerCase(Locale.ROOT);
                    require(message.contains("timeout") || message.contains("timed out"), "Server query timeout");
                }
            }
            verifyTotals(first,n,cents);
        }
        try (Connection next = open()) {
            require(!scalar(next,"SET spark.app.id",2).equals(oldApp), "New engine after connection close");
            verifyTotals(next,n,cents);
        }
    }
}
