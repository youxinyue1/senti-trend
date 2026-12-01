package com.sentitrend.boundary;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 边界类：健康检查与系统信息
 */
@RestController
@RequestMapping("/api")
public class HealthController {

    private final JdbcTemplate jdbcTemplate;

    @Value("${demo.mode:false}")
    private boolean demoMode;

    public HealthController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("status", "UP");
        result.put("demoMode", demoMode);
        try {
            Integer postCount = jdbcTemplate.queryForObject(
                    "SELECT COUNT(*) FROM post", Integer.class);
            result.put("database", "UP");
            result.put("postCount", postCount);
        } catch (Exception e) {
            result.put("database", "DOWN");
            result.put("dbError", e.getMessage());
        }
        return result;
    }
}
