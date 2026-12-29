package cn.qinghe.mall.service;

import cn.qinghe.mall.mapper.*;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import static cn.qinghe.mall.api.BusinessException.*;

@Service
public class BasketService {
    private final MemberMapper members;
    private final CatalogMapper catalog;
    private final CatalogService products;
    public BasketService(MemberMapper members, CatalogMapper catalog, CatalogService products) {
        this.members=members;
        this.catalog=catalog;
        this.products=products;
    }

    public Basket state(long uid) {
        return new Basket(members.cart(uid),members.favorites(uid),members.addresses(uid));
    }

    @Transactional
    public Basket change(long uid, long pid, int qty) {
        members.lock(uid);
        if (qty==0) members.remove(uid,pid);
        else {
            var p=products.available(pid);
            if (qty>p.stock()) throw conflict(p.name()+" 库存不足，仅剩 "+p.stock()+" 份");
            put(uid,pid,qty);
        }
        return state(uid);
    }

    private void put(long uid, long pid, int qty) {
        if (members.quantity(uid,pid)==null) members.add(uid,pid,qty);
        else members.change(uid,pid,qty);
    }

    @Transactional
    public Basket favorite(long uid, long pid, boolean add) {
        members.lock(uid);
        if (!add) members.unfavorite(uid,pid);
        else {
            products.available(pid);
            if (!members.favorites(uid).contains(pid)) members.favorite(uid,pid);
        }
        return state(uid);
    }

    @Transactional
    public Basket merge(long uid, Merge merge) {
        members.lock(uid);
        Set<Long> favorites=new HashSet<>(members.favorites(uid));
        for (Long pid: merge.favorites()) {
            var p=catalog.product(pid);
            if (p!=null && p.available() && favorites.add(pid)) members.favorite(uid,pid);
        }
        // 游客商品只在成功登录后合并。原有数量若超过当前库存，由顾客在购物车确认调整。
        for (Line line:merge.cart()) {
            var p=catalog.product(line.productId());
            if (p==null || !p.available() || p.stock()==0) continue;
            int existing=Objects.requireNonNullElse(members.quantity(uid,p.id()),0);
            int qty=Math.min(Math.min(99,p.stock()),existing+line.quantity());
            if (qty>existing) put(uid,p.id(),qty);
        }
        return state(uid);
    }

    @Transactional
    public Basket reorder(long uid, List<Item> items) {
        members.lock(uid);
        for (var item:items) {
            var p=catalog.product(item.productId());
            int total=Objects.requireNonNullElse(members.quantity(uid,item.productId()),0)+item.quantity();
            if (p==null || !p.available() || total>p.stock() || total>99)
                throw conflict(item.name()+" 已下架或可购数量不足，请重新挑选");
            put(uid,p.id(),total);
        }
        return state(uid);
    }

    @Transactional
    public Address save(long uid, Long id, AddressForm form) {
        members.lock(uid);
        Address old=id==null?null:members.address(uid,id);
        if (id!=null && old==null) throw missing("未找到收货地址");
        List<Address> list=members.addresses(uid);
        if (old==null && list.size()>=30) throw bad("最多保存 30 个地址");
        boolean preferred=form.isDefault() || list.isEmpty() || old!=null && old.isDefault();
        if (preferred) members.clearDefault(uid);
        if (id==null) {
            Key key=new Key();
            members.insertAddress(key,uid,form,preferred);
            id=key.id;
        } else members.updateAddress(id,uid,form,preferred);
        return members.address(uid,id);
    }

    @Transactional
    public void remove(long uid, long id) {
        members.lock(uid);
        if (members.deleteAddress(uid,id)==0) throw missing("未找到收货地址");
        var rest=members.addresses(uid);
        if (!rest.isEmpty() && !rest.get(0).isDefault()) members.selectDefault(uid,rest.get(0).id());
    }

    @Transactional
    public void setDefault(long uid, long id) {
        members.lock(uid);
        members.clearDefault(uid);
        if(members.selectDefault(uid,id)==0) throw missing("未找到收货地址");
    }
}
