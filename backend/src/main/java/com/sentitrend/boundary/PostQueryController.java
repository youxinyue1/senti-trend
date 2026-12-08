package com.sentitrend.boundary;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 边界类：帖子检索。
 * 按关键词、话题、平台、情感极性组合过滤，分页返回原始帖子与其情感判定结果。
 * 所有条件都走参数化 SQL，不拼接用户输入本身。
 */
@RestController
@RequestMapping("/api/posts")
public class PostQueryController {

    private final JdbcTemplate jdbcTemplate;

    public PostQueryController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @GetMapping
    public Map<String, Object> search(@RequestParam(required = false) String keyword,
                                      @RequestParam(required = false) Long topicId,
                                      @RequestParam(required = false) String platform,
                                      @RequestParam(required = false) String label,
                                      @RequestParam(defaultValue = "1") int page,
                                      @RequestParam(defaultValue = "20") int size) {
        int currentPage = Math.max(page, 1);
        int pageSize = Math.min(Math.max(size, 1), 100);

        StringBuilder where = new StringBuilder(" WHERE 1=1");
        List<Object> args = new ArrayList<>();
        if (keyword != null && !keyword.trim().isEmpty()) {
            where.append(" AND p.content ILIKE ?");
            args.add("%" + keyword.trim() + "%");
        }
        if (topicId != null) {
            where.append(" AND p.topic_id = ?");
            args.add(topicId);
        }
        if (platform != null && !platform.trim().isEmpty()) {
            where.append(" AND p.platform = ?");
            args.add(platform.trim());
        }
        if (label != null && !label.trim().isEmpty()) {
            where.append(" AND s.label = ?");
            args.add(label.trim());
        }

        Long total = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM post p LEFT JOIN sentiment_result s ON s.post_id = p.post_id" + where,
                Long.class, args.toArray());

        List<Object> pageArgs = new ArrayList<>(args);
        pageArgs.add(pageSize);
        pageArgs.add((currentPage - 1) * pageSize);

        List<Map<String, Object>> items = jdbcTemplate.query(
                "SELECT p.post_id, p.topic_id, t.name AS topic_name, p.platform, p.content," +
                "       p.publish_time, p.like_count, s.label, s.score, s.confidence, s.method, s.reason" +
                "  FROM post p" +
                "  LEFT JOIN topic t ON t.topic_id = p.topic_id" +
                "  LEFT JOIN sentiment_result s ON s.post_id = p.post_id" + where +
                " ORDER BY p.publish_time DESC LIMIT ? OFFSET ?",
                (rs, rowNum) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("postId", rs.getString("post_id"));
                    item.put("topicId", rs.getObject("topic_id"));
                    item.put("topicName", rs.getString("topic_name"));
                    item.put("platform", rs.getString("platform"));
                    item.put("content", rs.getString("content"));
                    item.put("publishTime", dateTime(rs, "publish_time"));
                    item.put("likeCount", rs.getInt("like_count"));
                    item.put("label", rs.getString("label"));
                    Object score = rs.getObject("score");
                    item.put("score", score == null ? null : ((Number) score).doubleValue());
                    item.put("confidence", rs.getString("confidence"));
                    item.put("method", rs.getString("method"));
                    item.put("reason", rs.getString("reason"));
                    return item;
                }, pageArgs.toArray());

        long totalCount = total == null ? 0L : total;
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("total", totalCount);
        result.put("page", currentPage);
        result.put("size", pageSize);
        result.put("pages", (totalCount + pageSize - 1) / pageSize);
        result.put("items", items);
        return result;
    }

    private static LocalDateTime dateTime(java.sql.ResultSet rs, String column) throws java.sql.SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toLocalDateTime();
    }
}
