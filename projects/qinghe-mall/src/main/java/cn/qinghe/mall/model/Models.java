package cn.qinghe.mall.model;

import com.fasterxml.jackson.annotation.JsonIgnore;
import java.time.LocalDateTime;
import java.util.List;

/** 查询模型只读。所有金额为分，订单的商品、单价和地址使用下单时的快照。 */
public final class Models {
    private Models() {}

    public static final class Key {
        public long id;
    }

    public record User(long id, String username, String nickname, @JsonIgnore String passwordHash,
                       String userRole, boolean enabled, LocalDateTime createdAt) {}
    public record Category(long id, String name, String icon, int sortNo, boolean enabled) {}
    public record Product(long id, long categoryId, String name, String description, String unit,
                          String origin, String image, int price, int listPrice, int stock,
                          String badge, boolean featured, boolean onSale, long version,
                          LocalDateTime createdAt, String categoryName, boolean available, long sold) {}
    public record Shop(boolean openForOrders, long catalogVersion) {}
    public record Catalog(List<Category> categories, List<Product> products, boolean open,
                          int freeShipping, int shippingFee, int paymentMinutes) {}
    public record CartLine(long productId, int quantity) {}
    public record Address(long id, long userId, String recipient, String phone, String area,
                          String detail, boolean isDefault) {}
    public record Basket(List<CartLine> cart, List<Long> favorites, List<Address> addresses) {}
    public enum Status { UNPAID, PAID, PACKING, SHIPPED, COMPLETED, CANCELLED }
    public record Order(long id, String orderNo, long userId, @JsonIgnore String requestId,
                        Status status, String recipient, String phone, String address,
                        String remark, long subtotal, int shipping, long total,
                        LocalDateTime createdAt, LocalDateTime expiresAt, LocalDateTime paidAt,
                        LocalDateTime shippedAt, LocalDateTime finishedAt, LocalDateTime cancelledAt,
                        LocalDateTime remindedAt, String cancelReason) {}
    public record Item(long orderId, long productId, String name, String image, String unit,
                       int price, int quantity) {}
    public record Event(long id, long orderId, Status status, String message, LocalDateTime createdAt) {}
    public record OrderView(Order order, List<Item> items, List<Event> events) {}
    public record OrderPage(long total, int page, int size, List<OrderView> orders) {}
    public record Rank(long productId, String name, String image, long quantity, long revenue) {}
    public record Day(String date, long orders, long paid, long revenue, long newUsers) {}
    public record Summary(long pending, long packing, long shipping, long lowStock,
                          long products, long customers) {}
    public record Report(Summary summary, List<Day> days, List<Rank> top) {}
    public record Notice(String kind, String orderNo) {}
}
