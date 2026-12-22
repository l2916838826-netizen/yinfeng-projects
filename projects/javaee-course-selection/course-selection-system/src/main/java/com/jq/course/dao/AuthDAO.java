package com.jq.course.dao;

import com.jq.course.model.LoginUser;
import com.jq.course.util.DBUtil;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

public class AuthDAO {
    public Optional<LoginUser> authenticate(String role, String account, String password) throws SQLException {
        if (role == null || account == null || password == null) {
            return Optional.empty();
        }

        String sql;
        switch (role) {
            case "STUDENT":
                sql = "SELECT student_id AS user_id, name AS display_name FROM student WHERE name = ? AND password = ?";
                break;
            case "TEACHER":
                sql = "SELECT teacher_id AS user_id, name AS display_name FROM teacher WHERE account = ? AND password = ?";
                break;
            case "ADMIN":
                sql = "SELECT account AS user_id, name AS display_name FROM administrator WHERE account = ? AND password = ?";
                break;
            default:
                return Optional.empty();
        }

        try (Connection connection = DBUtil.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, account.trim());
            statement.setString(2, password);
            try (ResultSet resultSet = statement.executeQuery()) {
                if (resultSet.next()) {
                    return Optional.of(new LoginUser(
                            role,
                            resultSet.getString("user_id"),
                            resultSet.getString("display_name")
                    ));
                }
            }
        }
        return Optional.empty();
    }
}
