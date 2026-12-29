package cn.qinghe.mall.config;

import java.nio.file.Path;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.*;

@Configuration
public class WebConfig implements WebMvcConfigurer {
    private final SessionGuard guard;
    private final Path uploads;
    public WebConfig(SessionGuard guard, @Value("${mall.uploads}") String folder) {
        this.guard=guard;
        this.uploads=Path.of(folder).toAbsolutePath().normalize();
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(guard).addPathPatterns("/api/**");
    }

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        String uri=uploads.toUri().toString();
        registry.addResourceHandler("/uploads/**")
            .addResourceLocations(uri.endsWith("/")?uri:uri+"/")
            .setCacheControl(CacheControl.maxAge(Duration.ofDays(7)));
    }
}
