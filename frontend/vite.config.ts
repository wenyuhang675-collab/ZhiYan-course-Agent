import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    open: true,
    proxy: {
      // 视频资产接口（上传/列表/解析状态）直连知识服务。
      // 原因：上传是大文件 multipart，经 Spring Boot 二次转发要手写 multipart 编码，
      // 且文件要多走一跳（浏览器→Java→Python）；直连少一跳、少一层故障点。
      // 注意顺序：这条必须放在下面的 "/api" 之前，否则会被更宽的规则吃掉。
      "/api/assets": {
        target: "http://localhost:8000",
        changeOrigin: true
      },
      "/api": {
        target: "http://localhost:8081",
        changeOrigin: true
      },
      // 课程视频由后端本地提供（阿里云 OSS 地址已过期）。
      // 视频流必须走真实转发，否则浏览器 Range 请求拿不到 206，进度条无法拖动。
      "/videos": {
        target: "http://localhost:8081",
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: "dist",
    sourcemap: true
  }
});
