package com.sentitrend.boundary;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 边界类：预警规则配置。
 */
@RestController
@RequestMapping("/api/rules")
public class RuleController {

    private static final String RULE_SELECT =
            "SELECT r.rule_id, r.topic_id, t.name AS topic_name, r.heat_threshold," +
            "       r.neg_ratio_threshold, r.duration_minutes, r.channel, r.enabled" +
            "  FROM alert_rule r JOIN topic t ON t.topic_id = r.topic_id";

    private final JdbcTemplate jdbcTemplate;

    public RuleController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    /** 规则列表。 */
    @GetMapping
    public List<Map<String, Object>> getRules() {
        return jdbcTemplate.query(RULE_SELECT + " ORDER BY r.rule_id", this::mapRule);
    }

    /** 新建规则，一条规则绑定一个话题。 */
    @PostMapping
    public ResponseEntity<?> createRule(@RequestBody RuleRequest request) {
        ResponseEntity<?> validationError = validate(request);
        if (validationError != null) {
            return validationError;
        }
        int duration = request.durationMinutes() == null ? 30 : request.durationMinutes();
        String channel = request.channel() == null || request.channel().isBlank()
                ? "DASHBOARD" : request.channel();
        int enabled = request.enabled() == null || request.enabled() ? 1 : 0;
        Long ruleId = jdbcTemplate.queryForObject(
                "INSERT INTO alert_rule" +
                " (topic_id, heat_threshold, neg_ratio_threshold, duration_minutes, channel, enabled)" +
                " VALUES (?, ?, ?, ?, ?, ?) RETURNING rule_id",
                Long.class, request.topicId(), request.heatThreshold(), request.negRatioThreshold(),
                duration, channel, enabled);
        return ResponseEntity.status(HttpStatus.CREATED).body(findRule(ruleId));
    }

    /** 更新规则。 */
    @PutMapping("/{id}")
    public ResponseEntity<?> updateRule(@PathVariable("id") long id, @RequestBody RuleRequest request) {
        if (findRule(id) == null) {
            return ResponseEntity.notFound().build();
        }
        ResponseEntity<?> validationError = validate(request);
        if (validationError != null) {
            return validationError;
        }
        int duration = request.durationMinutes() == null ? 30 : request.durationMinutes();
        String channel = request.channel() == null || request.channel().isBlank()
                ? "DASHBOARD" : request.channel();
        int enabled = request.enabled() == null || request.enabled() ? 1 : 0;
        jdbcTemplate.update(
                "UPDATE alert_rule SET topic_id = ?, heat_threshold = ?, neg_ratio_threshold = ?," +
                " duration_minutes = ?, channel = ?, enabled = ? WHERE rule_id = ?",
                request.topicId(), request.heatThreshold(), request.negRatioThreshold(),
                duration, channel, enabled, id);
        return ResponseEntity.ok(findRule(id));
    }

    /** 启用或停用规则。 */
    @PatchMapping("/{id}/enabled")
    public ResponseEntity<?> toggleRule(@PathVariable("id") long id,
                                        @RequestBody EnabledRequest request) {
        if (request.enabled() == null) {
            return ResponseEntity.badRequest().body(Map.of("error", "enabled 不能为空"));
        }
        int updated = jdbcTemplate.update(
                "UPDATE alert_rule SET enabled = ? WHERE rule_id = ?", request.enabled() ? 1 : 0, id);
        if (updated == 0) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok(findRule(id));
    }

    /** 删除规则。 */
    @DeleteMapping("/{id}")
    public ResponseEntity<?> deleteRule(@PathVariable("id") long id) {
        Long recordCount = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM alert_record WHERE rule_id = ?", Long.class, id);
        if (recordCount != null && recordCount > 0) {
            return ResponseEntity.status(HttpStatus.CONFLICT)
                    .body(Map.of("error", "规则已有预警记录，不能删除"));
        }
        int updated = jdbcTemplate.update("DELETE FROM alert_rule WHERE rule_id = ?", id);
        if (updated == 0) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok(Map.of("deleted", true, "ruleId", id));
    }

    private ResponseEntity<?> validate(RuleRequest request) {
        if (request.topicId() == null || request.heatThreshold() == null) {
            return ResponseEntity.badRequest().body(Map.of("error", "topicId 与 heatThreshold 不能为空"));
        }
        Long topicCount = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM topic WHERE topic_id = ?", Long.class, request.topicId());
        if (topicCount == null || topicCount == 0) {
            return ResponseEntity.badRequest().body(Map.of("error", "绑定话题不存在"));
        }
        return null;
    }

    private Map<String, Object> findRule(long id) {
        List<Map<String, Object>> rules = jdbcTemplate.query(
                RULE_SELECT + " WHERE r.rule_id = ?", this::mapRule, id);
        return rules.isEmpty() ? null : rules.get(0);
    }

    private Map<String, Object> mapRule(ResultSet rs, int rowNum) throws SQLException {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("ruleId", rs.getLong("rule_id"));
        item.put("topicId", rs.getLong("topic_id"));
        item.put("topicName", rs.getString("topic_name"));
        item.put("heatThreshold", rs.getDouble("heat_threshold"));
        Object negRatioThreshold = rs.getObject("neg_ratio_threshold");
        item.put("negRatioThreshold", negRatioThreshold == null
                ? null : ((Number) negRatioThreshold).doubleValue());
        item.put("durationMinutes", rs.getInt("duration_minutes"));
        item.put("channel", rs.getString("channel"));
        item.put("enabled", rs.getInt("enabled") == 1);
        return item;
    }

    /** 规则请求字段与 alert_rule 一一对应。 */
    public record RuleRequest(Long topicId, Double heatThreshold, Double negRatioThreshold,
                              Integer durationMinutes, String channel, Boolean enabled) {
    }

    public record EnabledRequest(Boolean enabled) {
    }
}
