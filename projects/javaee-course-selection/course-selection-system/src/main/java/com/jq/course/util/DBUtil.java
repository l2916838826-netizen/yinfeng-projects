package com.jq.course.util;

import java.io.IOException;
import java.io.InputStream;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class DBUtil {
    private static final Properties CONFIG = loadConfig();

    static {
        try {
            Class.forName(CONFIG.getProperty("driver"));
        } catch (ClassNotFoundException e) {
            throw new ExceptionInInitializerError("SQL Server JDBC 驱动未找到: " + e.getMessage());
        }
    }

    private DBUtil() {
    }

    private static Properties loadConfig() {
        Properties properties = new Properties();
        try (InputStream stream = DBUtil.class.getResourceAsStream("/db.properties")) {
            if (stream == null) {
                throw new IllegalStateException("找不到数据库配置文件 db.properties");
            }
            properties.load(stream);
            override(properties, "url", System.getenv("COURSE_DB_URL"));
            override(properties, "username", System.getenv("COURSE_DB_USER"));
            override(properties, "password", System.getenv("COURSE_DB_PASSWORD"));
            if (isBlank(properties.getProperty("username"))
                    || isBlank(properties.getProperty("password"))) {
                throw new IllegalStateException(
                        "请先设置环境变量 COURSE_DB_USER 与 COURSE_DB_PASSWORD，仓库不保存数据库凭据");
            }
            return properties;
        } catch (IOException e) {
            throw new IllegalStateException("数据库配置读取失败", e);
        }
    }

    private static void override(Properties properties, String key, String value) {
        if (value != null && !value.isBlank()) {
            properties.setProperty(key, value);
        }
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }

    public static Connection getConnection() throws SQLException {
        return DriverManager.getConnection(
                CONFIG.getProperty("url"),
                CONFIG.getProperty("username"),
                CONFIG.getProperty("password")
        );
    }
}
