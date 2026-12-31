package cn.qinghe.mall.api;

import cn.qinghe.mall.model.Models.User;
import cn.qinghe.mall.model.Requests.*;
import cn.qinghe.mall.service.Accounts;
import cn.qinghe.mall.config.SessionGuard;
import jakarta.servlet.http.*;
import jakarta.validation.Valid;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.*;
import static cn.qinghe.mall.config.SessionGuard.*;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private final Accounts accounts;
    @Value("${mall.demo}") boolean demo;
    @Value("${mall.async-orders}") boolean asyncOrders;

    public AuthController(Accounts accounts) { this.accounts=accounts; }

    public record SessionInfo(String csrf, User customer, User operator, boolean demo, boolean asyncOrders) {}

    @GetMapping("/session")
    public SessionInfo session(HttpSession session) {
        return new SessionInfo(SessionGuard.csrf(session),accounts.active((Long)session.getAttribute(CUSTOMER)),
            accounts.active((Long)session.getAttribute(OPERATOR)),demo,asyncOrders);
    }

    @PostMapping("/login")
    public SessionInfo login(@Valid @RequestBody Login form, @RequestParam(defaultValue="false") boolean admin,
                             HttpServletRequest request) {
        var user=accounts.authenticate(form,admin,request.getRemoteAddr());
        return enter(request,user,admin);
    }

    @PostMapping("/register")
    public SessionInfo register(@Valid @RequestBody Register form, HttpServletRequest request) {
        return enter(request,accounts.register(form,false),false);
    }

    @PostMapping("/logout")
    public SessionInfo logout(@RequestParam(defaultValue="false") boolean admin, HttpServletRequest request) {
        var s=request.getSession();
        s.removeAttribute(admin?OPERATOR:CUSTOMER);
        request.changeSessionId();
        return session(s);
    }

    private SessionInfo enter(HttpServletRequest request, User user, boolean admin) {
        var session=request.getSession();
        request.changeSessionId();
        session.setAttribute(admin?OPERATOR:CUSTOMER,user.id());
        return session(session);
    }
}
