package cn.qinghe.mall.service;

import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import javax.imageio.ImageIO;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;
import static cn.qinghe.mall.api.BusinessException.bad;

@Service
public class ImageStore {
    private final Path directory;

    public ImageStore(@Value("${mall.uploads}") String uploads) {
        directory=Path.of(uploads).toAbsolutePath().normalize();
    }

    public void validate(String url) {
        if (url.matches("/images/[pc][0-9]{1,3}\\.webp") &&
            (new ClassPathResource("static"+url).exists() || Files.exists(Path.of("web/public"+url)))) return;
        if (url.matches("/uploads/[a-f0-9-]{36}\\.(jpg|png)") &&
            Files.isRegularFile(directory.resolve(url.substring(9)))) return;
        throw bad("请选择图库中的图片或重新上传");
    }

    // 按文件内容读取像素并重新编码，文件名与格式由服务器决定。
    public String upload(MultipartFile file) throws IOException {
        if (file.isEmpty() || file.getSize()>4L*1024*1024) throw bad("请选择不超过 4 MB 的 JPG 或 PNG 图片");
        BufferedImage image;
        String format;
        try (var raw=file.getInputStream(); var input=ImageIO.createImageInputStream(raw)) {
            var readers=ImageIO.getImageReaders(input);
            if (!readers.hasNext()) throw bad("无法识别图片");
            var reader=readers.next();
            try {
                format=reader.getFormatName().toLowerCase(Locale.ROOT);
                if (!List.of("jpeg","jpg","png").contains(format)) throw bad("仅支持 JPG 或 PNG 图片");
                reader.setInput(input);
                if ((long)reader.getWidth(0)*reader.getHeight(0)>12000000)
                    throw bad("图片分辨率过大，请使用不超过 1200 万像素的图片");
                image=reader.read(0);
            } finally {
                reader.dispose();
            }
        } catch (IOException | IllegalArgumentException ex) {
            throw bad("图片内容损坏，请重新选择");
        }
        Files.createDirectories(directory);
        String name=UUID.randomUUID()+(format.equals("png")?".png":".jpg");
        if (!ImageIO.write(image,format,directory.resolve(name).toFile())) throw bad("无法保存该格式");
        return "/uploads/"+name;
    }
}
