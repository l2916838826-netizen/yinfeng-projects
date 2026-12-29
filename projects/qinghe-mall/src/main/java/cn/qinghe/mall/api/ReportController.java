package cn.qinghe.mall.api;

import cn.qinghe.mall.model.Models.Report;
import cn.qinghe.mall.service.ReportService;
import java.io.IOException;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/admin")
public class ReportController {
    private final ReportService service;
    public ReportController(ReportService service) { this.service=service; }

    @GetMapping("/report")
    Report report(@RequestParam(defaultValue="7") int days) { return service.report(days); }

    @GetMapping("/report.xlsx")
    ResponseEntity<byte[]> export(@RequestParam(defaultValue="7") int days) throws IOException {
        return ResponseEntity.ok().header("Content-Disposition","attachment; filename=qinghe-"+days+"d.xlsx")
            .contentType(MediaType.parseMediaType("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
            .body(service.excel(days));
    }
}
