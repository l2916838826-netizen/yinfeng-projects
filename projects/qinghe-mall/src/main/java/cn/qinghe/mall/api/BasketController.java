package cn.qinghe.mall.api;

import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import cn.qinghe.mall.service.BasketService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;
import static cn.qinghe.mall.config.SessionGuard.uid;

@RestController
@RequestMapping("/api/me")
public class BasketController {
    private final BasketService service;
    public BasketController(BasketService service) { this.service=service; }

    @GetMapping("/basket")
    Basket basket(HttpServletRequest req) { return service.state(uid(req)); }

    @PutMapping("/cart/{id}")
    Basket change(HttpServletRequest req, @PathVariable long id, @Valid @RequestBody Quantity quantity) {
        return service.change(uid(req),id,quantity.quantity());
    }

    @PutMapping("/favorites/{id}")
    Basket favorite(HttpServletRequest req, @PathVariable long id, @Valid @RequestBody Switch body) {
        return service.favorite(uid(req),id,body.enabled());
    }

    @PostMapping("/merge")
    Basket merge(HttpServletRequest req, @Valid @RequestBody Merge body) { return service.merge(uid(req),body); }

    @PostMapping("/addresses")
    Address create(HttpServletRequest req, @Valid @RequestBody AddressForm form) {
        return service.save(uid(req),null,form);
    }

    @PutMapping("/addresses/{id}")
    Address edit(HttpServletRequest req, @PathVariable long id, @Valid @RequestBody AddressForm form) {
        return service.save(uid(req),id,form);
    }

    @PutMapping("/addresses/{id}/default")
    void mark(HttpServletRequest req, @PathVariable long id) { service.setDefault(uid(req),id); }

    @DeleteMapping("/addresses/{id}")
    void remove(HttpServletRequest req, @PathVariable long id) { service.remove(uid(req),id); }
}
