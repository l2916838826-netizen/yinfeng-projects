package cn.qinghe.mall.api;

import cn.qinghe.mall.mapper.MemberMapper;
import cn.qinghe.mall.model.Models.User;
import cn.qinghe.mall.model.Requests.*;
import cn.qinghe.mall.service.Accounts;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.web.bind.annotation.*;
import static cn.qinghe.mall.config.SessionGuard.*;

@RestController
@RequestMapping("/api")
public class MemberController {
    private final MemberMapper members;
    private final Accounts accounts;
    public MemberController(MemberMapper members, Accounts accounts) {
        this.members=members;
        this.accounts=accounts;
    }

    @GetMapping("/admin/members")
    List<User> list(HttpServletRequest req) {
        requireManager(req);
        return members.members();
    }

    @PostMapping("/admin/staff")
    User create(HttpServletRequest req,@Valid @RequestBody Register form) {
        requireManager(req);
        return accounts.register(form,true);
    }

    @PutMapping("/admin/members/{id}")
    void toggle(HttpServletRequest req,@PathVariable long id,@Valid @RequestBody Switch form) {
        requireManager(req);
        if(members.toggle(id,form.enabled())!=1) throw BusinessException.bad("无法操作此账号");
    }

    @PutMapping({"/admin/password","/me/password"})
    void password(HttpServletRequest req,@Valid @RequestBody Password form) {
        accounts.password(uid(req),form);
    }
}
