package com.jq.course.dao;

import com.jq.course.model.CourseInfo;
import com.jq.course.model.OperationResult;
import com.jq.course.model.StudentCourse;
import com.jq.course.model.TeacherGradeRow;
import com.jq.course.model.TeacherOption;
import com.jq.course.util.DBUtil;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.util.ArrayList;
import java.util.List;

public class CourseDAO {
    public List<StudentCourse> listStudentCourses(String studentId) throws SQLException {
        String sql = """
                SELECT c.course_id, c.course_name, c.credit, t.name AS teacher_name,
                       c.classroom, c.class_time, sc.grade, sc.selected_at
                FROM dbo.sc sc
                JOIN dbo.course c ON c.course_id = sc.course_id
                JOIN dbo.teacher t ON t.teacher_id = c.teacher_id
                WHERE sc.student_id = ?
                ORDER BY sc.selected_at DESC, c.course_id
                """;
        List<StudentCourse> result = new ArrayList<>();
        try (Connection connection = DBUtil.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, studentId);
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    StudentCourse course = new StudentCourse();
                    course.setCourseId(rs.getString("course_id"));
                    course.setCourseName(rs.getString("course_name"));
                    course.setCredit(rs.getBigDecimal("credit"));
                    course.setTeacherName(rs.getString("teacher_name"));
                    course.setClassroom(rs.getString("classroom"));
                    course.setClassTime(rs.getString("class_time"));
                    course.setGrade(rs.getBigDecimal("grade"));
                    Timestamp selectedAt = rs.getTimestamp("selected_at");
                    course.setSelectedAt(selectedAt == null ? null : selectedAt.toLocalDateTime());
                    result.add(course);
                }
            }
        }
        return result;
    }

    public List<CourseInfo> listAvailableCourses(String studentId) throws SQLException {
        String sql = """
                SELECT c.course_id, c.course_name, c.credit, c.teacher_id, t.account AS teacher_account,
                       t.name AS teacher_name,
                       c.capacity, c.classroom, c.class_time, c.is_open,
                       (SELECT COUNT(*) FROM dbo.sc x WHERE x.course_id = c.course_id) AS selected_count
                FROM dbo.course c
                JOIN dbo.teacher t ON t.teacher_id = c.teacher_id
                WHERE c.is_open = 1
                  AND NOT EXISTS (
                      SELECT 1 FROM dbo.sc sc
                      WHERE sc.student_id = ? AND sc.course_id = c.course_id
                  )
                ORDER BY c.course_id
                """;
        return queryCourses(sql, studentId);
    }

    public List<CourseInfo> listAllCourses() throws SQLException {
        String sql = """
                SELECT c.course_id, c.course_name, c.credit, c.teacher_id, t.account AS teacher_account,
                       t.name AS teacher_name,
                       c.capacity, c.classroom, c.class_time, c.is_open,
                       (SELECT COUNT(*) FROM dbo.sc x WHERE x.course_id = c.course_id) AS selected_count
                FROM dbo.course c
                JOIN dbo.teacher t ON t.teacher_id = c.teacher_id
                ORDER BY c.course_id
                """;
        return queryCourses(sql, null);
    }

    public List<CourseInfo> listTeacherCourses(String teacherId) throws SQLException {
        String sql = """
                SELECT c.course_id, c.course_name, c.credit, c.teacher_id, t.account AS teacher_account,
                       t.name AS teacher_name,
                       c.capacity, c.classroom, c.class_time, c.is_open,
                       (SELECT COUNT(*) FROM dbo.sc x WHERE x.course_id = c.course_id) AS selected_count
                FROM dbo.course c
                JOIN dbo.teacher t ON t.teacher_id = c.teacher_id
                WHERE c.teacher_id = ?
                ORDER BY c.course_id
                """;
        return queryCourses(sql, teacherId);
    }

    private List<CourseInfo> queryCourses(String sql, String parameter) throws SQLException {
        List<CourseInfo> result = new ArrayList<>();
        try (Connection connection = DBUtil.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            if (parameter != null) {
                statement.setString(1, parameter);
            }
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    CourseInfo course = new CourseInfo();
                    course.setCourseId(rs.getString("course_id"));
                    course.setCourseName(rs.getString("course_name"));
                    course.setCredit(rs.getBigDecimal("credit"));
                    course.setTeacherId(rs.getString("teacher_id"));
                    course.setTeacherAccount(rs.getString("teacher_account"));
                    course.setTeacherName(rs.getString("teacher_name"));
                    course.setCapacity(rs.getInt("capacity"));
                    course.setSelectedCount(rs.getInt("selected_count"));
                    course.setClassroom(rs.getString("classroom"));
                    course.setClassTime(rs.getString("class_time"));
                    course.setOpen(rs.getBoolean("is_open"));
                    result.add(course);
                }
            }
        }
        return result;
    }

    public List<TeacherGradeRow> listTeacherGrades(String teacherId) throws SQLException {
        String sql = """
                SELECT c.course_id, c.course_name, s.student_id, s.name AS student_name, sc.grade
                FROM dbo.sc sc
                JOIN dbo.course c ON c.course_id = sc.course_id
                JOIN dbo.student s ON s.student_id = sc.student_id
                WHERE c.teacher_id = ?
                ORDER BY c.course_id, s.student_id
                """;
        List<TeacherGradeRow> result = new ArrayList<>();
        try (Connection connection = DBUtil.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, teacherId);
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    TeacherGradeRow row = new TeacherGradeRow();
                    row.setCourseId(rs.getString("course_id"));
                    row.setCourseName(rs.getString("course_name"));
                    row.setStudentId(rs.getString("student_id"));
                    row.setStudentName(rs.getString("student_name"));
                    row.setGrade(rs.getBigDecimal("grade"));
                    result.add(row);
                }
            }
        }
        return result;
    }

    public List<TeacherOption> listTeacherOptions() throws SQLException {
        String sql = """
                SELECT teacher_id, account, name
                FROM dbo.teacher
                ORDER BY teacher_id
                """;
        List<TeacherOption> result = new ArrayList<>();
        try (Connection connection = DBUtil.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                result.add(new TeacherOption(
                        rs.getString("teacher_id"),
                        rs.getString("account"),
                        rs.getString("name")
                ));
            }
        }
        return result;
    }

    public OperationResult enroll(String studentId, String courseId, String teacherAccount) throws SQLException {
        String courseSql = """
                SELECT c.capacity, c.is_open
                FROM dbo.course c WITH (UPDLOCK, HOLDLOCK)
                JOIN dbo.teacher t ON t.teacher_id = c.teacher_id
                WHERE c.course_id = ? AND t.account = ?
                """;
        String countSql = "SELECT COUNT(*) FROM dbo.sc WITH (UPDLOCK, HOLDLOCK) WHERE course_id = ?";
        String existsSql = "SELECT COUNT(*) FROM dbo.sc WHERE student_id = ? AND course_id = ?";
        String insertSql = "INSERT INTO dbo.sc(student_id, course_id, grade) VALUES (?, ?, NULL)";

        try (Connection connection = DBUtil.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int capacity;
                boolean open;
                try (PreparedStatement statement = connection.prepareStatement(courseSql)) {
                    statement.setString(1, courseId);
                    statement.setString(2, teacherAccount);
                    try (ResultSet rs = statement.executeQuery()) {
                        if (!rs.next()) {
                            connection.rollback();
                            return OperationResult.fail("课程号与任课教师不匹配，请核对后重试。");
                        }
                        capacity = rs.getInt("capacity");
                        open = rs.getBoolean("is_open");
                    }
                }

                if (!open) {
                    connection.rollback();
                    return OperationResult.fail("该课程当前未开放选课。");
                }

                int selectedCount;
                try (PreparedStatement statement = connection.prepareStatement(countSql)) {
                    statement.setString(1, courseId);
                    try (ResultSet rs = statement.executeQuery()) {
                        rs.next();
                        selectedCount = rs.getInt(1);
                    }
                }
                if (selectedCount >= capacity) {
                    connection.rollback();
                    return OperationResult.fail("该课程人数已满，请选择其他课程。");
                }

                try (PreparedStatement statement = connection.prepareStatement(existsSql)) {
                    statement.setString(1, studentId);
                    statement.setString(2, courseId);
                    try (ResultSet rs = statement.executeQuery()) {
                        rs.next();
                        if (rs.getInt(1) > 0) {
                            connection.rollback();
                            return OperationResult.fail("你已经选过该课程，不能重复选择。");
                        }
                    }
                }

                try (PreparedStatement statement = connection.prepareStatement(insertSql)) {
                    statement.setString(1, studentId);
                    statement.setString(2, courseId);
                    statement.executeUpdate();
                }
                connection.commit();
                return OperationResult.ok("选课成功，课程成绩当前为“未录入”。");
            } catch (SQLException | RuntimeException e) {
                connection.rollback();
                throw e;
            }
        }
    }

    public OperationResult dropCourse(String studentId, String courseId) throws SQLException {
        String sql = "DELETE FROM dbo.sc WHERE student_id = ? AND course_id = ?";
        try (Connection connection = DBUtil.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, studentId);
            statement.setString(2, courseId);
            if (statement.executeUpdate() == 0) {
                return OperationResult.fail("未找到对应的已选课程，可能已经退课。");
            }
        }
        return OperationResult.ok("退课成功，该课程已从你的课表中移除。");
    }

    public OperationResult saveCourse(
            String courseId,
            String courseName,
            BigDecimal credit,
            String teacherId,
            int capacity,
            String classroom,
            String classTime,
            boolean open
    ) throws SQLException {
        String updateSql = """
                UPDATE dbo.course
                SET course_name = ?, credit = ?, teacher_id = ?, capacity = ?,
                    classroom = ?, class_time = ?, is_open = ?
                WHERE course_id = ?
                """;
        String insertSql = """
                INSERT INTO dbo.course(course_id, course_name, credit, teacher_id, capacity,
                                       classroom, class_time, is_open)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """;

        try (Connection connection = DBUtil.getConnection()) {
            boolean exists;
            try (PreparedStatement check = connection.prepareStatement(
                    "SELECT COUNT(*) FROM dbo.course WHERE course_id = ?")) {
                check.setString(1, courseId);
                try (ResultSet rs = check.executeQuery()) {
                    rs.next();
                    exists = rs.getInt(1) > 0;
                }
            }

            String sql = exists ? updateSql : insertSql;
            try (PreparedStatement statement = connection.prepareStatement(sql)) {
                if (exists) {
                    statement.setString(1, courseName);
                    statement.setBigDecimal(2, credit);
                    statement.setString(3, teacherId);
                    statement.setInt(4, capacity);
                    statement.setString(5, classroom);
                    statement.setString(6, classTime);
                    statement.setBoolean(7, open);
                    statement.setString(8, courseId);
                } else {
                    statement.setString(1, courseId);
                    statement.setString(2, courseName);
                    statement.setBigDecimal(3, credit);
                    statement.setString(4, teacherId);
                    statement.setInt(5, capacity);
                    statement.setString(6, classroom);
                    statement.setString(7, classTime);
                    statement.setBoolean(8, open);
                }
                statement.executeUpdate();
            }
        } catch (SQLException e) {
            if ("23503".equals(e.getSQLState()) || (e.getMessage() != null && e.getMessage().contains("FOREIGN KEY"))) {
                return OperationResult.fail("任课教师不存在，请重新选择。");
            }
            throw e;
        }
        return OperationResult.ok("课程信息已保存。");
    }

    public OperationResult deleteCourse(String courseId) throws SQLException {
        try (Connection connection = DBUtil.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int removedEnrollments;
                try (PreparedStatement statement = connection.prepareStatement(
                        "DELETE FROM dbo.sc WHERE course_id = ?")) {
                    statement.setString(1, courseId);
                    removedEnrollments = statement.executeUpdate();
                }

                try (PreparedStatement statement = connection.prepareStatement(
                        "DELETE FROM dbo.course WHERE course_id = ?")) {
                    statement.setString(1, courseId);
                    if (statement.executeUpdate() == 0) {
                        connection.rollback();
                        return OperationResult.fail("课程不存在或已经被删除。");
                    }
                }

                connection.commit();
                if (removedEnrollments > 0) {
                    return OperationResult.ok("课程已删除，同时清除了 " + removedEnrollments + " 条选课记录。");
                }
                return OperationResult.ok("课程已删除。");
            } catch (SQLException | RuntimeException e) {
                connection.rollback();
                throw e;
            }
        }
    }

    public OperationResult updateGrade(
            String teacherId,
            String studentId,
            String courseId,
            BigDecimal grade
    ) throws SQLException {
        String sql = """
                UPDATE sc
                SET grade = ?
                FROM dbo.sc sc
                JOIN dbo.course c ON c.course_id = sc.course_id
                WHERE sc.student_id = ? AND sc.course_id = ? AND c.teacher_id = ?
                """;
        try (Connection connection = DBUtil.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, grade);
            statement.setString(2, studentId);
            statement.setString(3, courseId);
            statement.setString(4, teacherId);
            if (statement.executeUpdate() == 0) {
                return OperationResult.fail("未找到对应的选课记录，或该课程不属于当前教师。");
            }
        }
        return OperationResult.ok("成绩保存成功。");
    }
}
