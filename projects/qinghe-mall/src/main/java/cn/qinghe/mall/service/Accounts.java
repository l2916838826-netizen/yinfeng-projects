package cn.qinghe.mall.service;

import cn.qinghe.mall.mapper.MemberMapper;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import cn.qinghe.mall.api.BusinessException;
import static cn.qinghe.mall.api.BusinessException.*;

@Service
public class Accounts {
    private final MemberMapper db;
    private final BCryptPasswordEncoder passwords;
    private final String dummy;
    private record Attempt(long start, int count) {}
    private final ConcurrentHashMap<String,Attempt> attempts = new ConcurrentHashMap<>();

    public Accounts(MemberMapper db, BCryptPasswordEncoder passwords) {
        this.db=db;
        this.passwords=passwords;
        dummy=passwords.encode("anonymous");
    }

    public User active(Long id) {
        if (id==null) return null;
        User user=db.byId(id);
        return user!=null && user.enabled() ? user : null;
    }

    public User authenticate(Login form, boolean admin, String ip) {
        String name=form.username().trim().toLowerCase(Locale.ROOT);
        long now=System.nanoTime();
        long window=TimeUnit.MINUTES.toNanos(1);
        if (attempts.size()>1000) attempts.entrySet().removeIf(e -> now-e.getValue().start>window);
        var attempt=attempts.compute(ip,(k,v)->v==null || now-v.start>window ? new Attempt(now,1)
                                                                           : new Attempt(v.start,v.count+1));
        if (attempt.count>20) throw new BusinessException(HttpStatus.TOO_MANY_REQUESTS, "登录尝试过多，请稍后再试");
        User user=db.byName(name);
        checkLength(form.password());
        if (!passwords.matches(form.password(), user==null ? dummy : user.passwordHash())
            || user==null || !user.enabled() || admin == user.userRole().equals("CUSTOMER")) {
            throw bad("账号、密码或登录入口不正确，或账号已停用");
        }
        attempts.remove(ip);
        return user;
    }

    @Transactional
    public User register(Register form, boolean staff) {
        checkLength(form.password());
        String name=form.username().toLowerCase(Locale.ROOT);
        if (db.byName(name)!=null) throw conflict("该账号已注册");
        var key=new Key();
        db.insert(key,name,form.nickname().trim(),passwords.encode(form.password()),staff?"STAFF":"CUSTOMER");
        return db.byId(key.id);
    }

    @Transactional
    public void password(long uid, Password form) {
        checkLength(form.newPassword());
        checkLength(form.currentPassword());
        db.lock(uid);
        if(!passwords.matches(form.currentPassword(),db.byId(uid).passwordHash())) throw bad("原密码不正确");
        if(form.newPassword().equals(form.currentPassword())) throw bad("新密码与原密码不能相同");
        db.password(uid,passwords.encode(form.newPassword()));
    }

    private void checkLength(String password) {
        if (password.getBytes(StandardCharsets.UTF_8).length>72) throw bad("密码过长，请控制在 72 字节内");
    }
}
