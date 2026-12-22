(function () {
    "use strict";

    const roleHints = {
        STUDENT: { label: "学生姓名", account: "请输入演示学生甲", password: "请输入演示密码" },
        TEACHER: { label: "教师账号", account: "请输入 teacher01", password: "请输入教师密码" },
        ADMIN: { label: "管理员账号", account: "请输入 admin", password: "请输入管理员密码" }
    };

    function selectedRole() {
        const input = document.querySelector('input[name="role"]:checked');
        return input ? input.value : "STUDENT";
    }

    function updateLoginFields() {
        const accountLabel = document.getElementById("accountLabel");
        const account = document.getElementById("account");
        const password = document.getElementById("password");
        if (!accountLabel || !account || !password) {
            return;
        }
        const hint = roleHints[selectedRole()] || roleHints.STUDENT;
        accountLabel.textContent = hint.label;
        account.placeholder = hint.account;
        password.placeholder = hint.password;
    }

    document.querySelectorAll('input[name="role"]').forEach(function (radio) {
        radio.addEventListener("change", updateLoginFields);
    });
    updateLoginFields();

    document.querySelectorAll("[data-demo-role]").forEach(function (button) {
        button.addEventListener("click", function () {
            const role = button.dataset.demoRole;
            const radio = document.querySelector('input[name="role"][value="' + role + '"]');
            if (radio) {
                radio.checked = true;
            }
            const account = document.getElementById("account");
            const password = document.getElementById("password");
            if (account) {
                account.value = button.dataset.account || "";
            }
            if (password) {
                password.value = button.dataset.password || "";
            }
            updateLoginFields();
        });
    });

    document.querySelectorAll("[data-fill-course]").forEach(function (button) {
        button.addEventListener("click", function () {
            const courseInput = document.getElementById("courseIdInput");
            const teacherInput = document.getElementById("teacherInput");
            if (courseInput) {
                courseInput.value = button.dataset.courseId || "";
            }
            if (teacherInput) {
                teacherInput.value = button.dataset.teacherAccount || "";
            }
            if (courseInput) {
                courseInput.focus();
                courseInput.scrollIntoView({ behavior: "smooth", block: "center" });
            }
        });
    });

    const editor = document.getElementById("courseEditor");
    const editorTitle = document.getElementById("editorTitle");

    function clearEditor() {
        if (!editor) {
            return;
        }
        editor.reset();
        const courseId = document.getElementById("courseId");
        if (courseId) {
            courseId.readOnly = false;
        }
        const open = document.getElementById("open");
        if (open) {
            open.checked = true;
        }
        if (editorTitle) {
            editorTitle.textContent = "新建课程";
        }
    }

    document.querySelectorAll("[data-edit-course]").forEach(function (button) {
        button.addEventListener("click", function () {
            if (!editor) {
                return;
            }
            const values = {
                courseId: button.dataset.courseId,
                courseName: button.dataset.courseName,
                credit: button.dataset.credit,
                teacherId: button.dataset.teacherId,
                capacity: button.dataset.capacity,
                classroom: button.dataset.classroom,
                classTime: button.dataset.classTime
            };
            Object.keys(values).forEach(function (id) {
                const field = document.getElementById(id);
                if (field) {
                    field.value = values[id] || "";
                }
            });
            const courseId = document.getElementById("courseId");
            if (courseId) {
                courseId.readOnly = true;
            }
            const open = document.getElementById("open");
            if (open) {
                open.checked = button.dataset.open === "true";
            }
            if (editorTitle) {
                editorTitle.textContent = "修改课程";
            }
            editor.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    });

    const resetEditor = document.getElementById("resetEditor");
    if (resetEditor) {
        resetEditor.addEventListener("click", clearEditor);
    }

    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (!window.confirm(form.dataset.confirm || "确定执行此操作吗？")) {
                event.preventDefault();
            }
        });
    });
})();
