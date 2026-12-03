import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/**
 * 后台管理 Vite 配置（端口 5174，与前台 5173 区分）。
 *
 * 代理规则（顺序重要）：
 *   /api/admin  -> Spring Boot :8081（后台接口，需 JWT）
 *   /api/assets -> Python      :8000（上传/解析状态，直连避免 multipart 重编码）
 *   /api        -> Spring Boot :8081（其余业务接口）
 *   /videos     -> Spring Boot :8081（视频文件，需支持 Range）
 */
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      // 后台接口走 Spring（含鉴权）
      "/api/admin": {
        target: "http://127.0.0.1:8081",
        changeOrigin: true,
      },
      // 资产上传/解析直连 Python，避免 Java 侧 multipart 重编码
      "/api/assets": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      // 其余业务接口走 Spring
      "/api": {
        target: "http://127.0.0.1:8081",
        changeOrigin: true,
      },
      // 视频文件（需 Range 支持）
      "/videos": {
        target: "http://127.0.0.1:8081",
        changeOrigin: true,
      },
    },
  },
});
