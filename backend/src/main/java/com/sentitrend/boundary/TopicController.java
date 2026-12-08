package com.sentitrend.boundary;

import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 边界类：话题详情查询。
 */
@RestController
@RequestMapping("/api/topics")
public class TopicController {

    private final JdbcTemplate jdbcTemplate;

    public TopicController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    /**
     * 话题详情：24 小时趋势、词云、情感占比、最新帖子与关联预警。
     */
    @GetMapping("/{id}")
    public ResponseEntity<Map<String, Object>> getTopicDetail(@PathVariable("id") long id) {
        List<Map<String, Object>> topics = jdbcTemplate.query(
                "SELECT topic_id, name, heat, pos_ratio, neg_ratio, post_count," +
                "       first_seen, last_seen, status FROM topic WHERE topic_id = ?",
                this::mapTopic, id);
        if (topics.isEmpty()) {
            return ResponseEntity.notFound().build();
        }

        Map<String, Object> topic = topics.get(0);
        List<Map<String, Object>> trend = jdbcTemplate.query(
                "WITH buckets AS (" +
                "  SELECT generate_series(" +
                "    date_trunc('hour', NOW()) - INTERVAL '23 hours'," +
                "    date_trunc('hour', NOW()), INTERVAL '1 hour') AS bucket_start" +
                ") SELECT b.bucket_start AS hour, COUNT(p.post_id) AS post_count" +
                "  FROM buckets b LEFT JOIN post p ON p.topic_id = ?" +
                "    AND p.publish_time >= b.bucket_start" +
                "    AND p.publish_time < b.bucket_start + INTERVAL '1 hour'" +
                "  GROUP BY b.bucket_start ORDER BY b.bucket_start",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("hour", dateTime(rs, "hour"));
                    item.put("postCount", rs.getLong("post_count"));
                    return item;
                }, id);

        List<Map<String, Object>> keywords = jdbcTemplate.query(
                "SELECT word, weight FROM keyword WHERE topic_id = ? ORDER BY \"rank\" ASC",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("word", rs.getString("word"));
                    item.put("weight", rs.getDouble("weight"));
                    return item;
                }, id);

        double posRatio = topic.get("posRatio") == null ? 0.0 : (Double) topic.get("posRatio");
        double negRatio = topic.get("negRatio") == null ? 0.0 : (Double) topic.get("negRatio");
        Map<String, Object> sentiment = new LinkedHashMap<>();
        sentiment.put("posRatio", topic.get("posRatio"));
        sentiment.put("negRatio", topic.get("negRatio"));
        sentiment.put("neuRatio", BigDecimal.ONE.subtract(BigDecimal.valueOf(posRatio))
                .subtract(BigDecimal.valueOf(negRatio)).doubleValue());

        List<Map<String, Object>> posts = jdbcTemplate.query(
                "SELECT p.post_id, p.platform, p.content, p.publish_time, p.like_count," +
                "       s.label, s.score, s.method, s.reason" +
                "  FROM post p LEFT JOIN sentiment_result s ON s.post_id = p.post_id" +
                " WHERE p.topic_id = ? ORDER BY p.publish_time DESC LIMIT 20",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("postId", rs.getString("post_id"));
                    item.put("platform", rs.getString("platform"));
                    item.put("content", rs.getString("content"));
                    item.put("publishTime", dateTime(rs, "publish_time"));
                    item.put("likeCount", rs.getInt("like_count"));
                    item.put("label", rs.getString("label"));
                    item.put("score", nullableDouble(rs, "score"));
                    item.put("method", rs.getString("method"));
                    item.put("reason", rs.getString("reason"));
                    return item;
                }, id);

        List<Map<String, Object>> alerts = jdbcTemplate.query(
                "SELECT a.record_id, a.rule_id, r.topic_id, a.trigger_time," +
                "       a.heat_value, a.neg_ratio, a.status" +
                "  FROM alert_record a JOIN alert_rule r ON r.rule_id = a.rule_id" +
                " WHERE r.topic_id = ? ORDER BY a.trigger_time DESC",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("recordId", rs.getLong("record_id"));
                    item.put("ruleId", rs.getLong("rule_id"));
                    item.put("topicId", rs.getLong("topic_id"));
                    item.put("triggerTime", dateTime(rs, "trigger_time"));
                    item.put("heatValue", rs.getDouble("heat_value"));
                    item.put("negRatio", nullableDouble(rs, "neg_ratio"));
                    item.put("status", rs.getString("status"));
                    return item;
                }, id);

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("topic", topic);
        result.put("trend", trend);
        result.put("keywords", keywords);
        result.put("sentiment", sentiment);
        result.put("posts", posts);
        result.put("alerts", alerts);
        return ResponseEntity.ok(result);
    }

    private Map<String, Object> mapTopic(ResultSet rs, int rowNum) throws SQLException {
        Map<String, Object> topic = new LinkedHashMap<>();
        topic.put("topicId", rs.getLong("topic_id"));
        topic.put("name", rs.getString("name"));
        topic.put("heat", rs.getDouble("heat"));
        topic.put("posRatio", nullableDouble(rs, "pos_ratio"));
        topic.put("negRatio", nullableDouble(rs, "neg_ratio"));
        topic.put("postCount", rs.getInt("post_count"));
        topic.put("firstSeen", dateTime(rs, "first_seen"));
        topic.put("lastSeen", dateTime(rs, "last_seen"));
        topic.put("status", rs.getString("status"));
        return topic;
    }

    private static Double nullableDouble(ResultSet rs, String column) throws SQLException {
        Object value = rs.getObject(column);
        return value == null ? null : ((Number) value).doubleValue();
    }

    private static LocalDateTime dateTime(ResultSet rs, String column) throws SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toLocalDateTime();
    }
}
