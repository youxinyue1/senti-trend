package com.sentitrend.boundary;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 边界类：预警查询、已读处理与规则巡检。
 */
@RestController
@RequestMapping("/api/alerts")
public class AlertController {

    private static final String ALERT_SELECT =
            "SELECT a.record_id, a.rule_id, r.topic_id, t.name AS topic_name," +
            "       a.trigger_time, a.heat_value, a.neg_ratio, a.status, r.channel" +
            "  FROM alert_record a" +
            "  JOIN alert_rule r ON r.rule_id = a.rule_id" +
            "  JOIN topic t ON t.topic_id = r.topic_id";

    private final JdbcTemplate jdbcTemplate;
    private volatile Map<String, Object> lastRun;

    public AlertController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    /** 预警列表，可按状态过滤。 */
    @GetMapping
    public List<Map<String, Object>> getAlerts(@RequestParam(required = false) String status) {
        String sql = ALERT_SELECT;
        List<Object> args = new ArrayList<>();
        if (status != null && !status.isBlank()) {
            sql += " WHERE a.status = ?";
            args.add(status);
        }
        sql += " ORDER BY a.trigger_time DESC";
        return jdbcTemplate.query(sql, this::mapAlert, args.toArray());
    }

    /** 未读预警数。 */
    @GetMapping("/unread-count")
    public Map<String, Object> getUnreadCount() {
        Long count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM alert_record WHERE status = 'UNREAD'", Long.class);
        return Map.of("unreadCount", count == null ? 0L : count);
    }

    /** 仅未读记录允许转为已读。 */
    @PostMapping("/{id}/read")
    public ResponseEntity<?> markRead(@PathVariable("id") long id) {
        int updated = jdbcTemplate.update(
                "UPDATE alert_record SET status = 'READ' WHERE record_id = ? AND status = 'UNREAD'", id);
        if (updated == 1) {
            return ResponseEntity.ok(Map.of("recordId", id, "status", "READ"));
        }
        List<String> statuses = jdbcTemplate.query(
                "SELECT status FROM alert_record WHERE record_id = ?",
                (rs, rowNum) -> rs.getString("status"), id);
        if (statuses.isEmpty()) {
            return ResponseEntity.notFound().build();
        }
        Map<String, Object> error = new LinkedHashMap<>();
        error.put("error", "仅未读预警可标记为已读");
        error.put("recordId", id);
        error.put("currentStatus", statuses.get(0));
        return ResponseEntity.status(HttpStatus.CONFLICT).body(error);
    }

    /** 全部未读预警转为已读。 */
    @PostMapping("/read-all")
    public Map<String, Object> markAllRead() {
        int updated = jdbcTemplate.update(
                "UPDATE alert_record SET status = 'READ' WHERE status = 'UNREAD'");
        return Map.of("updatedCount", updated, "status", "READ");
    }

    /**
     * 立即巡检启用规则。每条规则只检查其绑定话题，同话题已有未读记录时抑制。
     */
    @PostMapping("/evaluate")
    public synchronized Map<String, Object> evaluate() {
        List<RuleCandidate> candidates = jdbcTemplate.query(
                "SELECT r.rule_id, r.topic_id, t.name AS topic_name, t.heat, t.neg_ratio," +
                "       r.heat_threshold, r.neg_ratio_threshold, r.duration_minutes," +
                "       EXTRACT(EPOCH FROM (NOW() - t.first_seen)) / 60.0 AS elapsed_minutes" +
                "  FROM alert_rule r JOIN topic t ON t.topic_id = r.topic_id" +
                " WHERE r.enabled = 1 ORDER BY r.rule_id",
                (rs, rowNum) -> new RuleCandidate(
                        rs.getLong("rule_id"), rs.getLong("topic_id"), rs.getString("topic_name"),
                        rs.getDouble("heat"), nullableDouble(rs, "neg_ratio"),
                        rs.getDouble("heat_threshold"), nullableDouble(rs, "neg_ratio_threshold"),
                        rs.getInt("duration_minutes"), nullableDouble(rs, "elapsed_minutes")));

        int triggeredCount = 0;
        int suppressedCount = 0;
        List<Map<String, Object>> ruleResults = new ArrayList<>();
        // 一次查出已有未读预警的话题，避免逐规则查询形成 N+1
        Set<Long> unreadTopicIds = new HashSet<>(jdbcTemplate.queryForList(
                "SELECT DISTINCT r.topic_id FROM alert_record a" +
                "  JOIN alert_rule r ON r.rule_id = a.rule_id" +
                " WHERE a.status = 'UNREAD'", Long.class));
        for (RuleCandidate candidate : candidates) {
            String resultStatus = "SKIPPED";
            String skipReason = null;
            if (candidate.heat() < candidate.heatThreshold()) {
                skipReason = "热度未达阈值";
            } else if (candidate.negRatioThreshold() == null) {
                skipReason = "负面占比阈值未配置";
            } else if (candidate.negRatio() == null
                    || candidate.negRatio() < candidate.negRatioThreshold()) {
                skipReason = "负面占比未达阈值";
            } else if (candidate.elapsedMinutes() == null) {
                skipReason = "缺少首次出现时间";
            } else if (candidate.elapsedMinutes() < candidate.durationMinutes()) {
                skipReason = "持续时长不足";
            } else if (unreadTopicIds.contains(candidate.topicId())) {
                resultStatus = "SUPPRESSED";
                skipReason = "该话题已有未读预警";
                suppressedCount++;
            } else {
                // 判重放在 INSERT 内一次完成：并发巡检时只有一条能落库；
                // alert_record 上的部分唯一索引（rule_id WHERE status='UNREAD'）兜底，
                // 冲突时 ON CONFLICT DO NOTHING 不抛异常，按抑制计数
                int inserted = jdbcTemplate.update(
                        "INSERT INTO alert_record (rule_id, heat_value, neg_ratio, status)" +
                        " SELECT ?, ?, ?, 'UNREAD'" +
                        "  WHERE NOT EXISTS (SELECT 1 FROM alert_record a" +
                        "                      JOIN alert_rule r ON r.rule_id = a.rule_id" +
                        "                     WHERE r.topic_id = ? AND a.status = 'UNREAD')" +
                        " ON CONFLICT DO NOTHING",
                        candidate.ruleId(), candidate.heat(), candidate.negRatio(),
                        candidate.topicId());
                if (inserted == 1) {
                    resultStatus = "TRIGGERED";
                    triggeredCount++;
                } else {
                    resultStatus = "SUPPRESSED";
                    skipReason = "并发巡检已由其他请求生成";
                    suppressedCount++;
                }
            }

            Map<String, Object> item = new LinkedHashMap<>();
            item.put("ruleId", candidate.ruleId());
            item.put("topicId", candidate.topicId());
            item.put("topicName", candidate.topicName());
            item.put("heatValue", candidate.heat());
            item.put("negRatio", candidate.negRatio());
            item.put("elapsedMinutes", candidate.elapsedMinutes());
            item.put("status", resultStatus);
            item.put("skipReason", skipReason);
            ruleResults.add(item);
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("runAt", LocalDateTime.now());
        result.put("checkedRuleCount", candidates.size());
        result.put("triggeredCount", triggeredCount);
        result.put("suppressedCount", suppressedCount);
        result.put("rules", ruleResults);
        lastRun = result;
        return result;
    }

    /** 最近一次巡检结果；服务重启后清空。 */
    @GetMapping("/last-run")
    public Map<String, Object> getLastRun() {
        Map<String, Object> result = lastRun;
        if (result != null) {
            return result;
        }
        Map<String, Object> empty = new LinkedHashMap<>();
        empty.put("runAt", null);
        empty.put("checkedRuleCount", 0);
        empty.put("triggeredCount", 0);
        empty.put("suppressedCount", 0);
        empty.put("rules", List.of());
        empty.put("message", "尚未执行巡检");
        return empty;
    }

    private Map<String, Object> mapAlert(ResultSet rs, int rowNum) throws SQLException {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("recordId", rs.getLong("record_id"));
        item.put("ruleId", rs.getLong("rule_id"));
        item.put("topicId", rs.getLong("topic_id"));
        item.put("topicName", rs.getString("topic_name"));
        item.put("triggerTime", dateTime(rs, "trigger_time"));
        item.put("heatValue", rs.getDouble("heat_value"));
        item.put("negRatio", nullableDouble(rs, "neg_ratio"));
        item.put("status", rs.getString("status"));
        item.put("channel", rs.getString("channel"));
        return item;
    }

    private static Double nullableDouble(ResultSet rs, String column) throws SQLException {
        Object value = rs.getObject(column);
        return value == null ? null : ((Number) value).doubleValue();
    }

    private static LocalDateTime dateTime(ResultSet rs, String column) throws SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toLocalDateTime();
    }

    private record RuleCandidate(long ruleId, long topicId, String topicName, double heat,
                                 Double negRatio, double heatThreshold, Double negRatioThreshold,
                                 int durationMinutes, Double elapsedMinutes) {
    }
}
