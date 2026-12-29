package cn.qinghe.mall.api;

import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import cn.qinghe.mall.service.*;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import java.io.IOException;
import java.util.Map;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import static cn.qinghe.mall.config.SessionGuard.requireManager;

@RestController
@RequestMapping("/api")
public class CatalogController {
    private final CatalogService service;
    private final ImageStore files;

    public CatalogController(CatalogService service, ImageStore files) {
        this.service=service;
        this.files=files;
    }

    @GetMapping("/public/catalog")
    Catalog list() { return service.list(false); }

    @GetMapping("/public/products/{id}")
    Product product(@PathVariable long id) { return service.available(id); }

    @GetMapping("/admin/catalog")
    Catalog admin() { return service.list(true); }

    @PutMapping("/admin/shop")
    void business(@Valid @RequestBody Switch data, HttpServletRequest req) {
        requireManager(req);
        service.business(data.enabled());
    }

    @PostMapping("/admin/images")
    Map<String,String> upload(@RequestParam("file") MultipartFile file) throws IOException {
        return Map.of("image",files.upload(file));
    }

    @PostMapping("/admin/products")
    Product add(@Valid @RequestBody ProductForm form) { return service.save(null,form); }

    @PutMapping("/admin/products/{id}")
    Product edit(@PathVariable long id, @Valid @RequestBody ProductForm form) { return service.save(id,form); }

    @PutMapping("/admin/products/{id}/sale")
    void toggle(@PathVariable long id, @Valid @RequestBody Switch form) { service.toggle(id,form.enabled()); }

    @PostMapping("/admin/categories")
    Category addCategory(@Valid @RequestBody CategoryForm form) { return service.saveCategory(null,form); }

    @PutMapping("/admin/categories/{id}")
    Category editCategory(@PathVariable long id, @Valid @RequestBody CategoryForm form) {
        return service.saveCategory(id,form);
    }

    @DeleteMapping("/admin/categories/{id}")
    void remove(@PathVariable long id) { service.deleteCategory(id); }
}
