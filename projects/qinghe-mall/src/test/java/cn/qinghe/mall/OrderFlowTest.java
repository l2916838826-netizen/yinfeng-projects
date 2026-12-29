package cn.qinghe.mall;

import cn.qinghe.mall.api.BusinessException;
import cn.qinghe.mall.mapper.*;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import cn.qinghe.mall.service.*;
import java.util.*;
import java.util.concurrent.*;
import java.time.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import static cn.qinghe.mall.model.Models.Status.*;
import static org.assertj.core.api.Assertions.*;
import static org.assertj.core.api.AssertionsForClassTypes.assertThatThrownBy;

@SpringBootTest(properties="spring.datasource.url=jdbc:h2:mem:qinghe;MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=15000")
@ActiveProfiles("test")
class OrderFlowTest {
    @Autowired CatalogMapper catalog;
    @Autowired CatalogService catalogService;
    @Autowired OrderService orders;
    @Autowired BasketService basket;
    @Autowired MemberMapper members;
    @Autowired ReportMapper reports;
    @Autowired ExpirationJob job;
    @Autowired JdbcTemplate jdbc;

    long buyer() {
        var key=new Key();
        var name=UUID.randomUUID().toString().replace("-","").substring(0,18);
        members.insert(key,name,"测试账号","-","CUSTOMER");
        basket.save(key.id,null,new AddressForm("测试","13800000000","上海市 浦东新区","青禾路 18 号",true));
        return key.id;
    }

    Checkout buy(long id,long pid,int quantity) {
        long sum=(long)catalog.product(pid).price()*quantity;
        return new Checkout(UUID.randomUUID().toString(),members.addresses(id).get(0).id(),
            List.of(new Line(pid,quantity)),"少用包装",sum+(sum<5900?600:0),false);
    }

    @Test
    void staleProductEditsCannotOverwriteReservedStock() {
        var before=catalog.product(7);
        long id=buyer();
        var order=orders.create(id,buy(id,7,1));
        var stale=new ProductForm(before.categoryId(),before.name(),before.description(),before.unit(),
            before.origin(),before.image(),before.price(),before.listPrice(),before.stock(),before.badge(),
            before.featured(),before.onSale(),before.version());
        assertThatThrownBy(()->catalogService.save(7L,stale)).isInstanceOf(BusinessException.class)
            .hasMessageContaining("库存");
        assertThat(catalog.product(7).stock()).isEqualTo(before.stock()-1);
        orders.cancel(id,order.order().orderNo(),"恢复测试库存");
        assertThat(catalog.product(7).stock()).isEqualTo(before.stock());
    }

    @Test
    void fullOrderAndRepeat() {
        long u=buyer(),other=buyer();
        int before=catalog.product(1).stock();
        var form=buy(u,1,2);
        var order=orders.create(u,form);
        var no=order.order().orderNo();
        assertThat(order.order().expiresAt()).isEqualTo(order.order().createdAt().plusMinutes(15));
        assertThat(orders.create(u,form).order().orderNo()).isEqualTo(no);
        assertThat(order.order().shipping()).isZero();
        assertThat(catalog.product(1).stock()).isEqualTo(before-2);
        assertThatThrownBy(()->orders.view(other,no)).isInstanceOf(BusinessException.class);
        assertThatThrownBy(()->orders.accept(no)).isInstanceOf(BusinessException.class);
        assertThat(orders.pay(u,no).order().status()).isEqualTo(PAID);
        assertThat(orders.pay(u,no).events()).hasSize(2);
        assertThat(orders.remind(u,no).events()).hasSize(3);
        assertThatThrownBy(()->orders.remind(u,no)).isInstanceOf(BusinessException.class);
        orders.accept(no);
        assertThatThrownBy(()->orders.cancel(u,no,"不需要了")).isInstanceOf(BusinessException.class);
        orders.ship(no);
        assertThat(orders.receive(u,no).order().status()).isEqualTo(COMPLETED);
        assertThat(orders.page(u,COMPLETED,"草莓",1,10).total()).isOne();
        assertThat(orders.page(null,COMPLETED,no,1,5).orders().get(0).events()).hasSize(6);
        assertThat(basket.reorder(u,order.items()).cart().get(0).quantity()).isEqualTo(2);
        var today=LocalDate.now().atStartOfDay();
        assertThat(reports.rank(today.minusDays(1),today.plusDays(2))).anyMatch(row->row.productId()==1 && row.quantity()>=2);
    }

    @Test
    void wrongAmountAndPartialFailureRollBack() {
        long u=buyer();
        int before=catalog.product(2).stock();
        long aid=members.addresses(u).get(0).id();
        basket.change(u,2,1);
        var forged=new Checkout(UUID.randomUUID().toString(),aid,List.of(new Line(2,1)),"",1,true);
        assertThatThrownBy(()->orders.create(u,forged)).isInstanceOf(BusinessException.class);
        assertThat(catalog.product(2).stock()).isEqualTo(before);
        var empty=new Checkout(UUID.randomUUID().toString(),aid,
                List.of(new Line(2,1),new Line(18,99)),"",1,false);
        assertThatThrownBy(()->orders.create(u,empty)).hasMessageContaining("库存");
        assertThat(catalog.product(2).stock()).isEqualTo(before);
        assertThat(members.cart(u)).containsExactly(new CartLine(2,1));
        var ok=new Checkout(UUID.randomUUID().toString(),aid,List.of(new Line(2,1)),"",2990,true);
        assertThat(orders.create(u,ok).order().total()).isEqualTo(2990);
        assertThat(members.cart(u)).isEmpty();
        assertThat(orders.page(u,null,"",1,10).total()).isOne();
    }

    @Test
    void timeoutAndRefundReleaseOnlyOnce() {
        long u=buyer();
        int before=catalog.product(4).stock();
        var no=orders.create(u,buy(u,4,1)).order().orderNo();
        jdbc.update("update shop_order set expires_at=? where order_no=?",LocalDateTime.now().minusSeconds(1),no);
        job.run();
        job.run();
        assertThat(orders.view(u,no).order().status()).isEqualTo(CANCELLED);
        assertThatThrownBy(()->orders.pay(u,no)).isInstanceOf(BusinessException.class);
        assertThat(catalog.product(4).stock()).isEqualTo(before);
        String second=orders.create(u,buy(u,4,2)).order().orderNo();
        orders.pay(u,second);
        orders.accept(second);
        orders.cancel(null,second,"无法配送");
        assertThat(orders.cancel(null,second,"重复处理").events()).hasSize(4);
        assertThat(catalog.product(4).stock()).isEqualTo(before);
        assertThat(catalog.product(4).sold()).isZero();
    }

    @Test
    void tenBuyersCompeteForThreeUnits() throws Exception {
        jdbc.update("update product set stock=3 where id=5");
        var ids=new ArrayList<Long>();
        for (int i=0;i<10;i++) ids.add(buyer());
        var start=new CountDownLatch(1);
        ExecutorService pool=Executors.newFixedThreadPool(10);
        try {
            var futures=new ArrayList<Future<Integer>>();
            for (long uid:ids) {
                var form=buy(uid,5,1);
                futures.add(pool.submit(()->{
                    start.await();
                    try { orders.create(uid,form); return 1; }
                    catch(BusinessException e) {
                        assertThat(e).hasMessageContaining("库存");
                        return 0;
                    }
                }));
            }
            start.countDown();
            int successes=0;
            for(var f:futures) successes+=f.get(20,TimeUnit.SECONDS);
            assertThat(successes).isEqualTo(3);
            assertThat(catalog.product(5).stock()).isZero();
        } finally { pool.shutdownNow(); }
    }

    @Test
    void addressAndCartIsolation() {
        long u=buyer(),b=buyer();
        var first=members.addresses(u).get(0);
        var second=basket.save(u,null,new AddressForm("李女士","13800000001","上海市 长宁区","示例路 2 号",true));
        assertThat(members.address(u,first.id()).isDefault()).isFalse();
        assertThatThrownBy(()->basket.setDefault(b,second.id())).isInstanceOf(BusinessException.class);
        assertThatThrownBy(()->orders.create(b,buy(u,1,1))).isInstanceOf(BusinessException.class);
        assertThat(members.addresses(b).get(0).isDefault()).isTrue();
        basket.remove(u,second.id());
        assertThat(members.address(u,first.id()).isDefault()).isTrue();
        basket.favorite(u,6,true);
        basket.change(u,6,1);
        assertThat(basket.state(b).cart()).isEmpty();
        assertThat(basket.state(b).favorites()).isEmpty();
    }
}
