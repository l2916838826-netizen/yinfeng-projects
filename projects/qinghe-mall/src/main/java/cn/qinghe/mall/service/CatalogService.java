package cn.qinghe.mall.service;

import cn.qinghe.mall.mapper.CatalogMapper;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import static cn.qinghe.mall.api.BusinessException.*;

@Service
public class CatalogService {
    private static final Logger LOG=LoggerFactory.getLogger(CatalogService.class);
    private final CatalogMapper db;
    private final StringRedisTemplate redis;
    private final ObjectMapper json;
    private final ImageStore files;
    @Value("${mall.redis}") boolean cacheEnabled;
    @Value("${mall.async-orders}") boolean asyncOrders;
    @Value("${mall.mq.queue}") String queue;
    @Value("${mall.free-shipping}") int freeShipping;
    @Value("${mall.shipping-fee}") int shippingFee;
    @Value("${mall.payment-minutes}") private int paymentMinutes;

    public CatalogService(CatalogMapper db, StringRedisTemplate redis, ObjectMapper json, ImageStore files) {
        this.db=db;
        this.redis=redis;
        this.json=json;
        this.files=files;
    }

    public int delivery(long subtotal) { return subtotal>=freeShipping ? 0 : shippingFee; }
    public int paymentMinutes() { return paymentMinutes; }

    public Catalog list(boolean admin) {
        Shop shop=db.shop();
        String key="qinghe:catalog:v1:"+(asyncOrders ? queue+":" : "")+shop.catalogVersion();
        if (!admin && cacheEnabled) {
            try {
                String cached=redis.opsForValue().get(key);
                if (cached!=null) return json.readValue(cached,Catalog.class);
            } catch (Exception ex) {
                LOG.warn("无法读取商品缓存，回退数据库：{}",ex.getMessage());
            }
        }
        List<Category> categories=db.categories();
        List<Product> products=db.products();
        if (!admin) {
            categories=categories.stream().filter(Category::enabled).toList();
            products=products.stream().filter(Product::available).toList();
        }
        var result=new Catalog(categories,products,shop.openForOrders(),freeShipping,shippingFee,paymentMinutes);
        if (!admin && cacheEnabled) {
            try {
                redis.opsForValue().set(key,json.writeValueAsString(result),Duration.ofMinutes(3));
            } catch (Exception ex) {
                LOG.warn("无法写入商品缓存：{}",ex.getMessage());
            }
        }
        return result;
    }

    public Product available(long pid) {
        Product p=db.product(pid);
        if (p==null || !p.available()) throw missing("商品已下架");
        return p;
    }

    @Transactional
    public Product save(Long id, ProductForm p) {
        if (db.category(p.categoryId())==null) throw bad("请选择有效分类");
        if (p.price()>p.listPrice()) throw bad("售价不能高于划线价");
        files.validate(p.image());
        if (id==null) {
            var key=new Key();
            db.insert(key,p);
            id=key.id;
        } else if (db.edit(id,p)!=1) throw conflict("商品信息或库存刚刚变化，请刷新后再编辑");
        db.bumpVersion();
        return db.product(id);
    }

    @Transactional
    public void toggle(long id, boolean enabled) {
        if (db.toggle(id,enabled)!=1) throw missing("未找到商品");
        db.bumpVersion();
    }

    @Transactional
    public Category saveCategory(Long id, CategoryForm c) {
        files.validate(c.icon());
        if (id==null) {
            var key=new Key();
            db.createCategory(key,c);
            id=key.id;
        } else if (db.editCategory(id,c)!=1) throw missing("未找到分类");
        db.bumpVersion();
        return db.category(id);
    }

    @Transactional
    public void deleteCategory(long id) {
        if (db.removeCategory(id)!=1) throw conflict("请先移走分类中的所有商品，再删除分类");
        db.bumpVersion();
    }

    public void business(boolean open) { db.business(open); }
}
