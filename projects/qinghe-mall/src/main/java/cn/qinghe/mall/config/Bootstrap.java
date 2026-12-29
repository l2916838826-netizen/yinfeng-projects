package cn.qinghe.mall.config;

import cn.qinghe.mall.mapper.*;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.core.io.ClassPathResource;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class Bootstrap implements SmartInitializingSingleton {
    private final CatalogMapper catalog;
    private final MemberMapper members;
    private final BCryptPasswordEncoder passwords;
    private final ObjectMapper json;
    @Value("${mall.demo}") boolean demo;
    @Value("${mall.admin-password}") String adminPassword;
    @Value("${server.address}") String bind;

    public Bootstrap(CatalogMapper catalog, MemberMapper members, BCryptPasswordEncoder passwords, ObjectMapper json) {
        this.catalog = catalog;
        this.members = members;
        this.passwords = passwords;
        this.json = json;
    }

    @Override
    @Transactional
    public void afterSingletonsInstantiated() {
        if (demo && !List.of("localhost", "127.0.0.1", "::1").contains(bind)) {
            throw new IllegalStateException("演示模式仅允许本机访问。对外使用请关闭 MALL_DEMO 并使用独立数据库。");
        }
        if (catalog.shop()!=null) {
            var root = members.byName("admin");
            var sample = members.byName("demo");
            if (!demo && (root == null || passwords.matches("Qinghe@2026", root.passwordHash()) ||
                    (sample != null && sample.enabled() && passwords.matches("Fresh@2026", sample.passwordHash())))) {
                throw new IllegalStateException("检测到默认演示账号，请更换独立数据库或先修改演示密码。");
            }
            return;
        }
        if (!demo && (adminPassword.isBlank() || adminPassword.length()<12 || adminPassword.length()>64
                    || adminPassword.getBytes(StandardCharsets.UTF_8).length>72
                    || "Qinghe@2026".equals(adminPassword))) {
            throw new IllegalStateException("首次启动需要设置 MALL_ADMIN_PASSWORD，12 至 64 个字符且不超过 72 字节。");
        }
        catalog.init();
        members.insert(new Key(), "admin", "青禾店长",
                passwords.encode(demo ? "Qinghe@2026" : adminPassword), "ADMIN");
        if (demo) {
            Key key = new Key();
            members.insert(key, "demo", "小禾", passwords.encode("Fresh@2026"), "CUSTOMER");
            members.insertAddress(new Key(), key.id,
                new AddressForm("体验用户", "13800000000", "上海市 浦东新区", "青禾路 18 号 1 栋 101 室（示例）", true), true);
        }
        String[] categories={"新鲜水果","时令蔬菜","肉禽蛋品","海鲜水产","乳品冷饮","烘焙糕点","休闲零食","酒水饮料","粮油主食"};
        long[] ids = new long[categories.length];
        for (int i=0; i<categories.length; i++) {
            Key key = new Key();
            catalog.createCategory(key, new CategoryForm(categories[i], "/images/c"+(i+1)+".webp", (i+1)*10, true));
            ids[i]=key.id;
        }
        try (var input = new ClassPathResource("seed/products.json").getInputStream()) {
            for (var p: json.readValue(input, ProductForm[].class)) {
                catalog.insert(new Key(), new ProductForm(ids[(int)p.categoryId()-1],p.name(),p.description(),
                    p.unit(),p.origin(),p.image(),p.price(),p.listPrice(),p.stock(),p.badge(),
                    p.featured(),p.onSale(),0));
            }
        } catch (IOException e) {
            throw new IllegalStateException("无法读取内置演示商品",e);
        }
    }
}
