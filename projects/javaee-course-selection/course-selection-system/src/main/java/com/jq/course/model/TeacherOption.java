package com.jq.course.model;

public class TeacherOption {
    private final String teacherId;
    private final String account;
    private final String name;

    public TeacherOption(String teacherId, String account, String name) {
        this.teacherId = teacherId;
        this.account = account;
        this.name = name;
    }

    public String getTeacherId() {
        return teacherId;
    }

    public String getAccount() {
        return account;
    }

    public String getName() {
        return name;
    }
}
