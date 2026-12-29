package cn.qinghe.mall;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayInputStream;
import java.util.*;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.assertj.core.api.Assertions.*;

@SpringBootTest(properties="spring.datasource.url=jdbc:h2:mem:api;MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1")
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ApiTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    @Test
    void incompleteUpdatesDoNotEraseTheCartOrChangeShopStatus() throws Exception {
        var s = new MockHttpSession();
        mvc.perform(get("/api/auth/session").session(s)).andExpect(status().isOk());
        String token = (String) s.getAttribute("csrf");
        for (boolean operator : List.of(false,true)) {
            var login = operator ? Map.of("username","admin","password","Qinghe@2026")
                                 : Map.of("username","demo","password","Fresh@2026");
            mvc.perform(post("/api/auth/login?admin=" + operator).session(s).header("X-CSRF-Token",token)
                    .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsBytes(login)))
                .andExpect(status().isOk());
        }
        mvc.perform(put("/api/me/cart/6").session(s).header("X-CSRF-Token",token)
                .contentType(MediaType.APPLICATION_JSON).content("{\"quantity\":2}"))
            .andExpect(status().isOk());
        for (String path : List.of("/api/me/cart/6","/api/admin/shop","/api/admin/products/1/sale")) {
            mvc.perform(put(path).session(s).header("X-CSRF-Token",token)
                    .contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isBadRequest());
        }
        mvc.perform(get("/api/me/basket").session(s)).andExpect(status().isOk())
            .andExpect(jsonPath("$.cart[0].quantity").value(2));
        mvc.perform(get("/api/public/catalog")).andExpect(status().isOk())
            .andExpect(jsonPath("$.open").value(true)).andExpect(jsonPath("$.products.length()").value(36));
    }

    @Test
    void authorizationAndExcel() throws Exception {
        var s=new MockHttpSession();
        mvc.perform(get("/api/public/catalog")).andExpect(status().isOk())
            .andExpect(jsonPath("$.products.length()").value(36))
            .andExpect(jsonPath("$.paymentMinutes").value(15));
        mvc.perform(get("/api/admin/orders")).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/auth/login").session(s)).andExpect(status().isForbidden());
        mvc.perform(get("/api/auth/session").session(s)).andExpect(status().isOk());
        String token=(String)s.getAttribute("csrf");
        mvc.perform(post("/api/auth/login").session(s).header("X-CSRF-Token",token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(Map.of("username","demo","password","Fresh@2026"))))
            .andExpect(status().isOk()).andExpect(jsonPath("$.customer.passwordHash").doesNotExist());
        mvc.perform(get("/api/admin/members").session(s)).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/me/basket").session(s)).andExpect(status().isOk())
            .andExpect(jsonPath("$.addresses[0].isDefault").value(true));
        mvc.perform(put("/api/me/cart/3").session(s).header("X-CSRF-Token",token)
                .contentType(MediaType.APPLICATION_JSON).content("{\"quantity\":-1}"))
            .andExpect(status().isBadRequest());
        mvc.perform(post("/api/auth/login?admin=true").session(s).header("X-CSRF-Token",token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(Map.of("username","admin","password","Qinghe@2026"))))
            .andExpect(status().isOk()).andExpect(jsonPath("$.operator.userRole").value("ADMIN"))
            .andExpect(jsonPath("$.customer.username").value("demo"));
        var bytes=mvc.perform(get("/api/admin/report.xlsx?days=7").session(s))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsByteArray();
        try(var book=new XSSFWorkbook(new ByteArrayInputStream(bytes))) {
            assertThat(book.getNumberOfSheets()).isEqualTo(2);
            assertThat(book.getSheetAt(0).getLastRowNum()).isEqualTo(8);
            assertThat(book.getSheetAt(0).getRow(8).getCell(0).getStringCellValue()).isEqualTo("合计");
        }
        mvc.perform(post("/api/auth/logout?admin=true").session(s).header("X-CSRF-Token",token))
            .andExpect(status().isOk()).andExpect(jsonPath("$.operator").isEmpty());
        mvc.perform(get("/api/admin/report").session(s)).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/me/basket").session(s)).andExpect(status().isOk());
    }
}
