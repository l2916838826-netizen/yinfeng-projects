package cn.qinghe.mall.api;

import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import cn.qinghe.mall.service.*;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import cn.qinghe.mall.checkout.OrderSubmissions;
import cn.qinghe.mall.checkout.Submission.Receipt;
import org.springframework.http.ResponseEntity;
import java.util.List;
import org.springframework.web.bind.annotation.*;
import static cn.qinghe.mall.config.SessionGuard.uid;

@RestController
@RequestMapping("/api")
public class OrderController {
    private final OrderService service;
    private final BasketService basket;
    private final OrderSubmissions submissions;
    public OrderController(OrderService service, BasketService basket, OrderSubmissions submissions) {
        this.service=service;
        this.basket=basket;
        this.submissions=submissions;
    }

    @PostMapping("/me/orders")
    ResponseEntity<?> create(HttpServletRequest request, @Valid @RequestBody Checkout form) {
        long user = uid(request);
        if (submissions.enabled()) return ResponseEntity.accepted().body(submissions.enqueue(user, form));
        return ResponseEntity.ok(service.create(user, form));
    }

    @GetMapping("/me/order-requests/{requestId}")
    Receipt progress(HttpServletRequest req, @PathVariable String requestId) {
        return submissions.progress(uid(req), requestId);
    }

    @GetMapping("/me/order-requests")
    List<Receipt> pending(HttpServletRequest req) {
        return submissions.pending(uid(req));
    }

    @GetMapping("/me/orders")
    OrderPage list(HttpServletRequest req, @RequestParam(required=false) Status status,
        @RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,
        @RequestParam(defaultValue="8") int size) {
        return service.page(uid(req),status,q,page,size);
    }

    @GetMapping("/me/orders/{no}")
    OrderView detail(HttpServletRequest req,@PathVariable String no) { return service.view(uid(req),no); }

    @PostMapping("/me/orders/{no}/pay")
    OrderView pay(HttpServletRequest req,@PathVariable String no) { return service.pay(uid(req),no); }

    @PostMapping("/me/orders/{no}/cancel")
    OrderView cancel(HttpServletRequest req,@PathVariable String no,@Valid @RequestBody Reason body) {
        return service.cancel(uid(req),no,body.reason());
    }

    @PostMapping("/me/orders/{no}/receive")
    OrderView receive(HttpServletRequest req,@PathVariable String no) { return service.receive(uid(req),no); }

    @PostMapping("/me/orders/{no}/remind")
    OrderView remind(HttpServletRequest req,@PathVariable String no) { return service.remind(uid(req),no); }

    @PostMapping("/me/orders/{no}/reorder")
    Basket again(HttpServletRequest req,@PathVariable String no) {
        return basket.reorder(uid(req),service.view(uid(req),no).items());
    }

    @GetMapping("/admin/orders")
    OrderPage admin(@RequestParam(required=false) Status status,
        @RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,
        @RequestParam(defaultValue="10") int size) {
        return service.page(null,status,q,page,size);
    }

    @GetMapping("/admin/orders/{no}")
    OrderView adminDetail(@PathVariable String no) { return service.view(null,no); }

    @PostMapping("/admin/orders/{no}/accept")
    OrderView accept(@PathVariable String no) { return service.accept(no); }

    @PostMapping("/admin/orders/{no}/ship")
    OrderView ship(@PathVariable String no) { return service.ship(no); }

    @PostMapping("/admin/orders/{no}/cancel")
    OrderView reject(@PathVariable String no,@Valid @RequestBody Reason body) {
        return service.cancel(null,no,body.reason());
    }
}
