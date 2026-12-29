package cn.qinghe.mall.service;

import cn.qinghe.mall.mapper.*;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.stream.Collectors;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import static cn.qinghe.mall.api.BusinessException.*;
import static cn.qinghe.mall.model.Models.Status.*;

@Service
public class OrderService {
    private final CatalogMapper catalog;
    private final CatalogService products;
    private final MemberMapper members;
    private final OrderMapper orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(CatalogMapper catalog, CatalogService products, MemberMapper members,
                        OrderMapper orders, ApplicationEventPublisher publisher, Clock clock) {
        this.catalog=catalog;
        this.products=products;
        this.members=members;
        this.orders=orders;
        this.publisher=publisher;
        this.clock=clock;
    }

    public OrderPage page(Long uid, Status status, String q, int page, int size) {
        if(page<1 || page>1000000 || size<1 || size>50 || q.length()>100) throw bad("分页或搜索参数不正确");
        String query=q.trim();
        long count=orders.count(uid,status,query);
        return new OrderPage(count,page,size,
                views(orders.page(uid,status,query,size,(page-1)*size)));
    }

    private List<OrderView> views(List<Order> data) {
        if (data.isEmpty()) return List.of();
        var ids=data.stream().map(Order::id).toList();
        var items=orders.items(ids).stream().collect(Collectors.groupingBy(Item::orderId));
        var events=orders.events(ids).stream().collect(Collectors.groupingBy(Event::orderId));
        return data.stream().map(o -> new OrderView(o,items.getOrDefault(o.id(),List.of()),
            events.getOrDefault(o.id(),List.of()))).toList();
    }

    public OrderView view(Long uid, String no) {
        Order order=ensureOwner(orders.find(no),uid);
        return views(List.of(order)).get(0);
    }

    private Order ensureOwner(Order o, Long uid) {
        if (o==null || (uid!=null && uid.longValue()!=o.userId())) throw missing("未找到该订单");
        return o;
    }

    /** 同一顾客的购物车与提交操作串行；不同顾客按商品主键升序预占，避免交叉锁。 */
    @Transactional
    public OrderView create(long uid, Checkout form) {
        members.lock(uid);
        var previous=orders.previous(uid,form.requestId());
        if (previous!=null) return view(uid,previous.orderNo());
        if (!catalog.shop().openForOrders()) throw conflict("商家正在休息，暂不接受新订单");
        var address=members.address(uid,form.addressId());
        if (address==null) throw bad("请选择自己的收货地址");
        var lines=new TreeMap<Long,Integer>();
        for (var line:form.items()) {
            if (lines.put(line.productId(),line.quantity())!=null) throw bad("商品不可重复提交");
        }
        var snapshots=new ArrayList<Item>();
        long subtotal=0;
        for (var row:lines.entrySet()) {
            long pid=row.getKey();
            int qty=row.getValue();
            if (form.fromCart() && !Objects.equals(members.quantity(uid,pid),qty))
                throw conflict("购物车已变更，请重新确认");
            catalog.lock(pid);
            var product=products.available(pid);
            if (catalog.reserve(pid,qty,product.price(),product.version())!=1)
                throw conflict(product.name()+" 库存不足或已下架，请刷新购物车");
            subtotal+=((long)product.price())*qty;
            snapshots.add(new Item(0,pid,product.name(),product.image(),product.unit(),product.price(),qty));
        }
        int delivery=products.delivery(subtotal);
        if (subtotal+delivery!=form.expectedTotal()) throw conflict("订单金额有变化，请重新核对后提交");
        var now=LocalDateTime.now(clock);
        String no="QH"+now.format(DateTimeFormatter.ofPattern("yyMMddHHmmss"))+
            UUID.randomUUID().toString().substring(0,8).toUpperCase(Locale.ROOT);
        var key=new Key();
        orders.create(key,new Order(0,no,uid,form.requestId(),UNPAID,address.recipient(),address.phone(),
            address.area()+" "+address.detail(),form.remark().trim(),subtotal,delivery,subtotal+delivery,
            now,now.plusMinutes(products.paymentMinutes()),null,null,null,null,null,null));
        for (var item:snapshots) {
            orders.add(new Item(key.id,item.productId(),item.name(),item.image(),item.unit(),item.price(),item.quantity()));
            if (form.fromCart()) members.remove(uid,item.productId());
        }
        orders.event(key.id,UNPAID,"订单已提交，等待支付",now);
        catalog.bumpVersion();
        return view(uid,no);
    }

    @Transactional
    public OrderView pay(long uid, String no) {
        var order=ensureOwner(orders.lock(no),uid);
        if (order.paidAt()!=null && order.status()!=CANCELLED) return view(uid,no);
        check(order,UNPAID);
        var now=LocalDateTime.now(clock);
        if (!now.isBefore(order.expiresAt())) {
            close(order,"超时未支付，系统自动取消",now);
        } else {
            move(order,PAID,"模拟支付成功，等待商家接单",null,now);
            catalog.bumpVersion();
            publisher.publishEvent(new Notice("PAID",no));
        }
        return view(uid,no);
    }

    @Transactional
    public OrderView cancel(Long uid, String no, String reason) {
        var order=ensureOwner(orders.lock(no),uid);
        if (order.status()==CANCELLED) return view(uid,no);
        if (uid==null) check(order,PAID,PACKING);
        else check(order,UNPAID,PAID);
        close(order,(uid==null?"商家取消：":"顾客取消：")+reason.trim(),LocalDateTime.now(clock));
        return view(uid,no);
    }

    @Transactional
    public void expire(String no) {
        Order order=orders.lock(no);
        var now=LocalDateTime.now(clock);
        if (order!=null && order.status()==UNPAID && !now.isBefore(order.expiresAt()))
            close(order,"超时未支付，系统自动取消",now);
    }

    private void close(Order order, String reason, LocalDateTime now) {
        String message=reason+(order.paidAt()==null?"":"，已模拟原路退款");
        move(order,CANCELLED,message,reason,now);
        for (Item item:orders.items(List.of(order.id()))) catalog.release(item.productId(),item.quantity());
        catalog.bumpVersion();
        if(order.paidAt()!=null) publisher.publishEvent(new Notice("CANCELLED",order.orderNo()));
    }

    @Transactional
    public OrderView accept(String no) {
        var order=ensureOwner(orders.lock(no),null);
        check(order,PAID);
        move(order,PACKING,"商家已接单，正在备货",null,LocalDateTime.now(clock));
        return view(null,no);
    }

    @Transactional
    public OrderView ship(String no) {
        var order=ensureOwner(orders.lock(no),null);
        check(order,PACKING);
        move(order,SHIPPED,"商品已发出，配送中",null,LocalDateTime.now(clock));
        return view(null,no);
    }

    @Transactional
    public OrderView receive(long uid,String no) {
        var order=ensureOwner(orders.lock(no),uid);
        check(order,SHIPPED);
        move(order,COMPLETED,"顾客已确认收货",null,LocalDateTime.now(clock));
        publisher.publishEvent(new Notice("COMPLETED",no));
        return view(uid,no);
    }

    @Transactional
    public OrderView remind(long uid, String no) {
        var order=ensureOwner(orders.lock(no),uid);
        check(order,PAID,PACKING,SHIPPED);
        var now=LocalDateTime.now(clock);
        if(order.remindedAt()!=null && now.isBefore(order.remindedAt().plusMinutes(5)))
            throw conflict("商家已收到提醒，5 分钟后可以再次催单");
        orders.remind(order.id(),now);
        orders.event(order.id(),order.status(),"已提醒商家尽快处理",now);
        publisher.publishEvent(new Notice("REMIND",no));
        return view(uid,no);
    }

    private void check(Order o, Status... allowed) {
        if (!Arrays.asList(allowed).contains(o.status())) throw conflict("订单状态已变化，请刷新查看");
    }

    private void move(Order order, Status next, String message, String reason, LocalDateTime now) {
        if (orders.transition(order.id(),order.status(),next,now,reason)!=1) throw conflict("操作冲突，请刷新重试");
        orders.event(order.id(),next,message,now);
    }
}
