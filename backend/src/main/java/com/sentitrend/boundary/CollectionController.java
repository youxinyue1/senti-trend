package com.sentitrend.boundary;

import com.sentitrend.control.SchedulerService;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * 边界类：采集相关接口
 * POST /api/collect/trigger  手动触发采集（管理员操作；定时调度复用同一控制类）
 * POST /api/collect/refresh  只重算分析结果（情感、话题占比、热度），不重新采数
 * GET  /api/collect/tasks    查看任务列表（状态、重试次数、失败原因）
 */
@RestController
@RequestMapping("/api/collect")
public class CollectionController {

    private final SchedulerService schedulerService;
    private final JdbcTemplate jdbcTemplate;

    public CollectionController(SchedulerService schedulerService, JdbcTemplate jdbcTemplate) {
        this.schedulerService = schedulerService;
        this.jdbcTemplate = jdbcTemplate;
    }

    @PostMapping("/trigger")
    public Map<String, Object> trigger(@RequestParam Long sourceId,
                                       @RequestParam(required = false) String keyword) {
        String taskId = schedulerService.trigger(sourceId, keyword);
        Map<String, Object> task = jdbcTemplate.queryForMap(
                "SELECT task_id, status, fetch_count, retry_count, error_msg FROM crawl_task WHERE task_id=?",
                taskId);
        return task;
    }

    /**
     * 只重算分析结果：对未判定帖子跑情感、聚合话题正负占比、重算热度。
     * 用于导入外部语料后刷新看板，避免为了触发分析而重复采集。
     */
    @PostMapping("/refresh")
    public Map<String, Object> refresh() {
        schedulerService.refreshAnalysis();
        return Map.of("status", "OK");
    }

    @GetMapping("/tasks")
    public List<Map<String, Object>> tasks() {
        return jdbcTemplate.queryForList(
                "SELECT task_id, source_id, keyword, status, plan_time, fetch_count, retry_count, error_msg " +
                "FROM crawl_task ORDER BY plan_time DESC LIMIT 20");
    }

    /**
     * 数据源清单：名称、类型、限速与累计任务数，供“采集任务”页展示与选择。
     */
    @GetMapping("/sources")
    public List<Map<String, Object>> sources() {
        return jdbcTemplate.queryForList(
                "SELECT s.id, s.name, s.type, s.endpoint, s.rate_limit, s.enabled," +
                "       COUNT(t.task_id) AS task_count, MAX(t.plan_time) AS last_run" +
                "  FROM data_source s LEFT JOIN crawl_task t ON t.source_id = s.id" +
                " GROUP BY s.id, s.name, s.type, s.endpoint, s.rate_limit, s.enabled" +
                " ORDER BY s.id");
    }
}
