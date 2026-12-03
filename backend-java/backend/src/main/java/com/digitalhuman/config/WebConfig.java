package com.digitalhuman.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * 本地视频静态资源映射。
 *
 * <p>阿里云 OSS 的视频地址已过期，改由后端直接提供本地视频：
 * {@code /videos/039-deadlock.mp4} → {@code <项目>/backend/videos/039-deadlock.mp4}
 *
 * <p>Spring 的 {@code ResourceHttpRequestHandler} 原生支持 HTTP Range，
 * 因此浏览器可以正常拖动进度条（这一点很关键，否则视频只能从头顺序播放）。
 */
@Configuration
public class WebConfig implements WebMvcConfigurer {

    /** 视频目录，默认取运行目录下的 videos/，可用 zhiyan.video-dir 覆盖 */
    @Value("${zhiyan.video-dir:}")
    private String videoDir;

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        Path dir = (videoDir == null || videoDir.isBlank())
                ? Paths.get("videos").toAbsolutePath()
                : Paths.get(videoDir).toAbsolutePath();

        String location = dir.toUri().toString();
        if (!location.endsWith("/")) {
            location = location + "/";
        }

        registry.addResourceHandler("/videos/**")
                .addResourceLocations(location)
                .setCachePeriod(3600);
    }
}
