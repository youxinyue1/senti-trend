package com.sentitrend.boundary;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.io.InputStream;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 边界类：看板接口（对应类清单 DashboardController）
 * 提供热点榜单、看板总览、处理流水线与离线评测结果。
 * 返回结构采用 LinkedHashMap，不依赖 entity 包。
 */
@RestController
@RequestMapping("/api/dashboard")
public class DashboardController {

    private final JdbcTemplate jdbcTemplate;
    private final ObjectMapper objectMapper = new ObjectMapper();

    public DashboardController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    /**
     * 榜单：按热度降序返回活跃话题
     */
    @GetMapping("/ranking")
    public List<Map<String, Object>> getRanking() {
        return jdbcTemplate.query(
                "SELECT topic_id, name, heat, pos_ratio, neg_ratio, post_count," +
                "       first_seen, last_seen, status FROM topic" +
                " WHERE status = 'ACTIVE' ORDER BY heat DESC",
                (rs, rowNum) -> {
                    Map<String, Object> t = new LinkedHashMap<>();
                    t.put("topicId", rs.getLong("topic_id"));
                    t.put("name", rs.getString("name"));
                    t.put("heat", rs.getDouble("heat"));
                    t.put("posRatio", nullableDouble(rs, "pos_ratio"));
                    t.put("negRatio", nullableDouble(rs, "neg_ratio"));
                    t.put("postCount", rs.getInt("post_count"));
                    t.put("firstSeen", dateTime(rs, "first_seen"));
                    t.put("lastSeen", dateTime(rs, "last_seen"));
                    t.put("status", rs.getString("status"));
                    return t;
                });
    }

    private static Double nullableDouble(java.sql.ResultSet rs, String column) throws java.sql.SQLException {
        Object value = rs.getObject(column);
        return value == null ? null : ((Number) value).doubleValue();
    }

    private static LocalDateTime dateTime(java.sql.ResultSet rs, String column) throws java.sql.SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toLocalDateTime();
    }

    /**
     * 总览：活跃话题、近 24 小时帖子、未读预警与启用规则数量。
     */
    @GetMapping("/summary")
    public Map<String, Object> getSummary() {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("activeTopicCount", jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM topic WHERE status = 'ACTIVE'", Long.class));
        result.put("posts24h", jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM post WHERE publish_time >= NOW() - INTERVAL '24 hours'", Long.class));
        result.put("unreadAlertCount", jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM alert_record WHERE status = 'UNREAD'", Long.class));
        result.put("enabledRuleCount", jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM alert_rule WHERE enabled = 1", Long.class));
        return result;
    }

    /**
     * 处理流水线：把“采集→清洗→去重→聚类→情感→热度→预警”七个环节的真实处理量
     * 一次性汇总给前端，用于首页展示系统到底做了什么。
     */
    @GetMapping("/pipeline")
    public Map<String, Object> getPipeline() {
        long postCount = count("SELECT COUNT(*) FROM post");
        long fingerprinted = count("SELECT COUNT(simhash) FROM post");
        long activeTopics = count("SELECT COUNT(*) FROM topic WHERE status = 'ACTIVE'");
        long keywordCount = count("SELECT COUNT(*) FROM keyword");
        long sourceCount = count("SELECT COUNT(*) FROM data_source");
        long taskCount = count("SELECT COUNT(*) FROM crawl_task");
        long ruleEnabled = count("SELECT COUNT(*) FROM alert_rule WHERE enabled = 1");
        long alertTotal = count("SELECT COUNT(*) FROM alert_record");
        long alertUnread = count("SELECT COUNT(*) FROM alert_record WHERE status = 'UNREAD'");
        long judged = count("SELECT COUNT(*) FROM sentiment_result");
        long llmCount = count("SELECT COUNT(*) FROM sentiment_result WHERE method = 'LLM'");
        long ruleHigh = count("SELECT COUNT(*) FROM sentiment_result " +
                "WHERE method = 'RULE' AND confidence = 'HIGH'");
        long ruleLow = count("SELECT COUNT(*) FROM sentiment_result " +
                "WHERE method = 'RULE' AND confidence = 'LOW'");

        List<Map<String, Object>> stages = new ArrayList<>();
        stages.add(stage("collect", "采集入库", postCount, "条",
                sourceCount + " 个数据源 · 累计 " + taskCount + " 次任务"));
        stages.add(stage("clean", "清洗规范化", postCount, "条",
                "去 URL / @ / 表情，保留话题词"));
        stages.add(stage("dedup", "SimHash 去重", fingerprinted, "条",
                "64 位指纹，汉明距离 ≤ 3"));
        stages.add(stage("cluster", "话题聚类", activeTopics, "个",
                "相似度 θ=0.6 · 最小簇 5 条"));
        stages.add(stage("sentiment", "情感判定", judged, "条",
                "规则直判 " + ruleHigh + " · 大模型 " + llmCount));
        stages.add(stage("heat", "热度计算", activeTopics, "个",
                "三因子加权 + 24 小时半衰期"));
        stages.add(stage("alert", "预警巡检", alertUnread, "条",
                "启用规则 " + ruleEnabled + " 条 · 记录 " + alertTotal + " 条"));

        Map<String, Object> sentiment = new LinkedHashMap<>();
        sentiment.put("total", judged);
        sentiment.put("ruleHigh", ruleHigh);
        sentiment.put("ruleLow", ruleLow);
        sentiment.put("llm", llmCount);
        sentiment.put("undetermined", Math.max(0, postCount - judged));

        Map<String, Object> labels = new LinkedHashMap<>();
        labels.put("POS", 0L);
        labels.put("NEU", 0L);
        labels.put("NEG", 0L);
        for (Map<String, Object> row : jdbcTemplate.queryForList(
                "SELECT label, COUNT(*) AS total FROM sentiment_result GROUP BY label")) {
            Object label = row.get("label");
            Object total = row.get("total");
            if (label != null && total != null) {
                labels.put(label.toString(), ((Number) total).longValue());
            }
        }

        List<Map<String, Object>> hourly = jdbcTemplate.query(
                "WITH buckets AS (" +
                "  SELECT generate_series(date_trunc('hour', NOW()) - INTERVAL '23 hours'," +
                "    date_trunc('hour', NOW()), INTERVAL '1 hour') AS bucket_start)" +
                " SELECT b.bucket_start AS hour, COUNT(p.post_id) AS post_count" +
                "  FROM buckets b LEFT JOIN post p" +
                "    ON p.publish_time >= b.bucket_start" +
                "   AND p.publish_time < b.bucket_start + INTERVAL '1 hour'" +
                "  GROUP BY b.bucket_start ORDER BY b.bucket_start",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("hour", dateTime(rs, "hour"));
                    item.put("postCount", rs.getLong("post_count"));
                    return item;
                });

        List<Map<String, Object>> platforms = jdbcTemplate.query(
                "SELECT platform, COUNT(*) AS total FROM post GROUP BY platform ORDER BY total DESC",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("platform", rs.getString("platform"));
                    item.put("postCount", rs.getLong("total"));
                    return item;
                });

        Map<String, Object> latestTask = null;
        List<Map<String, Object>> tasks = jdbcTemplate.query(
                "SELECT task_id, status, fetch_count, retry_count, plan_time" +
                "  FROM crawl_task ORDER BY plan_time DESC LIMIT 1",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("taskId", rs.getString("task_id"));
                    item.put("status", rs.getString("status"));
                    item.put("fetchCount", rs.getInt("fetch_count"));
                    item.put("retryCount", rs.getInt("retry_count"));
                    item.put("planTime", dateTime(rs, "plan_time"));
                    return item;
                });
        if (!tasks.isEmpty()) {
            latestTask = tasks.get(0);
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("stages", stages);
        result.put("sentiment", sentiment);
        result.put("labels", labels);
        result.put("hourly", hourly);
        result.put("platforms", platforms);
        result.put("latestTask", latestTask);
        result.put("keywordCount", keywordCount);
        result.put("generatedAt", LocalDateTime.now().withNano(0).toString());
        return result;
    }

    /**
     * 离线评测：读取打包在 classpath 下的 evaluation.json（由 docs/experiments 的评测脚本产出）。
     */
    @GetMapping("/evaluation")
    public Map<String, Object> getEvaluation() {
        try (InputStream in = new ClassPathResource("evaluation.json").getInputStream()) {
            @SuppressWarnings("unchecked")
            Map<String, Object> data = objectMapper.readValue(in, Map.class);
            return data;
        } catch (Exception e) {
            Map<String, Object> empty = new LinkedHashMap<>();
            empty.put("available", false);
            empty.put("message", "评测结果文件缺失：" + e.getMessage());
            return empty;
        }
    }

    private long count(String sql) {
        Long value = jdbcTemplate.queryForObject(sql, Long.class);
        return value == null ? 0L : value;
    }

    private Map<String, Object> stage(String key, String name, long value, String unit, String detail) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("key", key);
        item.put("name", name);
        item.put("value", value);
        item.put("unit", unit);
        item.put("detail", detail);
        return item;
    }
}
