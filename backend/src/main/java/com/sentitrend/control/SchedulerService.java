package com.sentitrend.control;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

import java.nio.file.Paths;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 控制类：采集调度（对应类清单 SchedulerService）
 * 职责：创建任务、按数据源类型选择适配器、游标增量拉取、
 * 清洗去重入库、失败指数退避重试（上限3次）。
 * 采集成功后调用分析层的 /cluster 与 /heat，把话题、关键词与热度写回数据库。
 *
 * <p>与算法服务的分工：Java 负责取数与入库，Python 负责聚类与打分，
 * 两者之间只传 JSON，不共享数据结构，算法服务可单独重启。
 *
 * <p>三条用于审计的约定：
 * <ol>
 *   <li>聚合与出榜失败不影响采集结论——任务状态在采集成功时即为 SUCCESS，
 *       聚类异常只记日志，不能把已入库的一批帖子回标成 FAILED。</li>
 *   <li>话题按名称幂等更新：同一话题跨轮次累加帖子量并刷新热度，
 *       不再每轮新插一行，否则榜单会出现同名重复条目且热度永不更新。</li>
 *   <li>聚类请求按 500 条分批，算法调用带连接与读取超时，
 *       避免大批量一次 POST 造成内存峰值与线程无限等待。</li>
 * </ol>
 */
@Service
public class SchedulerService {

    private static final Logger log = LoggerFactory.getLogger(SchedulerService.class);

    private static final int MAX_RETRY = 3;
    private static final long RETRY_BASE_MS = 200L; // 演示环境取短退避，生产按分钟级
    private static final int GROWTH_WINDOW_HOURS = 2;
    private static final int CLUSTER_BATCH = 500;
    private static final int SENTIMENT_BATCH = 50;
    private static final int ALGO_CONNECT_TIMEOUT_MS = 3000;
    private static final int ALGO_READ_TIMEOUT_MS = 60000;
    private static final int ARCHIVE_AFTER_HOURS = 24;

    private final JdbcTemplate jdbcTemplate;
    private final Deduplicator deduplicator;
    private final TextPreprocessor preprocessor;
    private final FileAdapter fileAdapter;
    private final MockAdapter mockAdapter;
    private final RestTemplate restTemplate;

    /**
     * 按数据源维护的增量游标。
     *
     * <p>post 表没有 source_id 列，无法从库里反推“某数据源已采到哪”，
     * 因此不能再用全局 MAX(publish_time)：那会让一个数据源把另一个数据源
     * 的旧帖全部挡掉。这里在控制类内按 sourceId 记录，进程重启后退化为
     * 全量重放，由 postId 幂等与 SimHash 判重兜底，不会产生重复数据。
     */
    private final Map<Long, LocalDateTime> cursorBySource = new ConcurrentHashMap<>();

    @Value("${algo.base-url:http://localhost:8000}")
    private String algoBaseUrl;

    public SchedulerService(JdbcTemplate jdbcTemplate, Deduplicator deduplicator,
                            TextPreprocessor preprocessor,
                            FileAdapter fileAdapter, MockAdapter mockAdapter) {
        this.jdbcTemplate = jdbcTemplate;
        this.deduplicator = deduplicator;
        this.preprocessor = preprocessor;
        this.fileAdapter = fileAdapter;
        this.mockAdapter = mockAdapter;
        this.restTemplate = buildRestTemplate();
    }

    private static RestTemplate buildRestTemplate() {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(ALGO_CONNECT_TIMEOUT_MS);
        factory.setReadTimeout(ALGO_READ_TIMEOUT_MS);
        return new RestTemplate(factory);
    }

    /**
     * 触发一次采集任务，返回 taskId。
     * 时序对应图4-3：trigger → fetch → 逐条 isDuplicate/segment → updateStatus → cluster/heat。
     */
    public String trigger(Long sourceId, String keyword) {
        String taskId = UUID.randomUUID().toString().replace("-", "").substring(0, 32);
        jdbcTemplate.update(
                "INSERT INTO crawl_task(task_id, source_id, keyword, status, plan_time) VALUES (?,?,?,?,NOW())",
                taskId, sourceId, keyword, "RUNNING");

        int count;
        try {
            count = doFetch(taskId, sourceId, keyword);
        } catch (Exception e) {
            log.error("采集失败 taskId={} sourceId={}", taskId, sourceId, e);
            jdbcTemplate.update(
                    "UPDATE crawl_task SET status='FAILED', error_msg=? WHERE task_id=?",
                    truncate(e.getMessage()), taskId);
            return taskId;
        }

        jdbcTemplate.update(
                "UPDATE crawl_task SET status='SUCCESS', fetch_count=? WHERE task_id=?",
                count, taskId);

        // 采集已成功。聚类与出榜属于下游，失败只能记日志，不能回改任务状态。
        try {
            refreshTopics();
        } catch (Exception e) {
            log.warn("聚类或出榜失败，保留上一轮榜单 taskId={}", taskId, e);
        }
        return taskId;
    }

    /** 带退避重试的拉取与入库，返回入库条数 */
    private int doFetch(String taskId, Long sourceId, String keyword) throws Exception {
        Exception last = null;
        for (int attempt = 0; attempt <= MAX_RETRY; attempt++) {
            if (attempt > 0) {
                jdbcTemplate.update(
                        "UPDATE crawl_task SET retry_count=? WHERE task_id=?",
                        attempt, taskId);
                Thread.sleep(RETRY_BASE_MS * (1L << (attempt - 1))); // 指数退避
            }
            try {
                return fetchAndStore(sourceId, keyword);
            } catch (Exception e) {
                last = e;
            }
        }
        throw last;
    }

    private int fetchAndStore(Long sourceId, String keyword) throws Exception {
        Object[] ds = jdbcTemplate.queryForObject(
                "SELECT type, endpoint FROM data_source WHERE id=? AND enabled=1",
                (rs, i) -> new Object[]{rs.getString("type"), rs.getString("endpoint")},
                sourceId);
        if (ds == null) throw new IllegalStateException("数据源不存在或已停用: " + sourceId);

        String type = (String) ds[0];
        String endpoint = (String) ds[1];

        LocalDateTime since = cursorBySource.get(sourceId);

        DataSourceAdapter adapter = switch (type) {
            case "FILE" -> fileAdapter;
            case "MOCK" -> mockAdapter;
            default -> throw new IllegalStateException("暂不支持的类型: " + type);
        };
        List<RawPost> raws = (adapter instanceof FileAdapter)
                ? fileAdapter.fetchFrom(Paths.get(endpoint), keyword, since)
                : adapter.fetch(keyword, since);

        int stored = 0;
        LocalDateTime maxSeen = since;
        for (RawPost raw : raws) {
            if (raw.getPublishTime() != null
                    && (maxSeen == null || raw.getPublishTime().isAfter(maxSeen))) {
                maxSeen = raw.getPublishTime();
            }
            if (deduplicator.existsByPostId(raw.getPostId())) continue; // 幂等
            String normalized = preprocessor.normalize(raw.getContent());
            if (normalized.length() < 5) continue; // 噪声过滤：过短无信息量
            List<String> tokens = preprocessor.segment(normalized);
            long fp = deduplicator.simhash(tokens);
            if (deduplicator.isDuplicate(fp)) continue;
            jdbcTemplate.update(
                    "INSERT INTO post(post_id, platform, content, publish_time, like_count, simhash) " +
                    "VALUES (?,?,?,?,?,?)",
                    raw.getPostId(), raw.getPlatform(), normalized,
                    Timestamp.valueOf(raw.getPublishTime()), raw.getLikeCount(), fp);
            stored++;
        }
        if (maxSeen != null) {
            cursorBySource.put(sourceId, maxSeen);
        }
        return stored;
    }

    /**
     * 供边界类调用的分析刷新入口：不采数，只跑聚类、情感与热度。
     * 导入外部语料后用它刷新看板，避免为了触发分析而重复采集。
     */
    public void refreshAnalysis() {
        refreshTopics();
    }

    /**
     * 调用分析层的 /cluster 与 /heat，把未归簇帖子组织成话题并写入热度。
     * 失败时只记录日志，保留上一轮榜单，不写入半成品数据。
     */
    private void refreshTopics() {
        List<Map<String, Object>> posts = jdbcTemplate.query(
                "SELECT post_id, platform, content, publish_time FROM post " +
                "WHERE topic_id IS NULL ORDER BY publish_time",
                (rs, i) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("postId", rs.getString("post_id"));
                    item.put("platform", rs.getString("platform"));
                    item.put("content", rs.getString("content"));
                    item.put("publishTime", rs.getTimestamp("publish_time").toLocalDateTime().toString());
                    return item;
                });
        if (posts.isEmpty()) {
            refreshSentimentQuietly();
            refreshHeatAndArchive();
            return;
        }

        for (int from = 0; from < posts.size(); from += CLUSTER_BATCH) {
            List<Map<String, Object>> chunk =
                    posts.subList(from, Math.min(from + CLUSTER_BATCH, posts.size()));
            Map<String, Object> clusterResp = postJson("/cluster", Map.of("posts", chunk));
            @SuppressWarnings("unchecked")
            List<Map<String, Object>> topics =
                    (List<Map<String, Object>>) clusterResp.get("topics");
            if (topics == null) continue;
            for (Map<String, Object> topic : topics) {
                upsertTopic(topic);
            }
        }
        refreshSentimentQuietly();
        refreshHeatAndArchive();
    }

    /** 情感判定失败不影响聚类与出榜，只记录日志并保留上一轮结果 */
    private void refreshSentimentQuietly() {
        try {
            refreshSentiment();
        } catch (Exception e) {
            log.warn("情感判定失败，保留上一轮情感结果", e);
        }
    }

    /**
     * 对尚未判定的帖子调用 /sentiment/batch 并写入 sentiment_result，
     * 随后按话题聚合正负占比回写 topic.pos_ratio / neg_ratio。
     * 这两步是把 F5 接进主链路的必要环节：没有它们，看板占比与预警的
     * 负面占比条件永远读不到真实数据。
     */
    private void refreshSentiment() {
        List<Map<String, Object>> pending = jdbcTemplate.query(
                "SELECT p.post_id, p.content FROM post p " +
                "LEFT JOIN sentiment_result s ON s.post_id = p.post_id " +
                "WHERE s.post_id IS NULL ORDER BY p.publish_time LIMIT ?",
                (rs, i) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("postId", rs.getString("post_id"));
                    item.put("text", rs.getString("content"));
                    return item;
                }, SENTIMENT_BATCH);
        if (!pending.isEmpty()) {
            for (int from = 0; from < pending.size(); from += SENTIMENT_BATCH) {
                List<Map<String, Object>> chunk =
                        pending.subList(from, Math.min(from + SENTIMENT_BATCH, pending.size()));
                Map<String, Object> resp = postJson("/sentiment/batch", Map.of("items", chunk));
                @SuppressWarnings("unchecked")
                List<Map<String, Object>> items =
                        (List<Map<String, Object>>) resp.get("items");
                if (items == null) continue;
                for (Map<String, Object> item : items) {
                    jdbcTemplate.update(
                            "INSERT INTO sentiment_result(post_id, label, score, confidence, method, reason) " +
                            "VALUES (?,?,?,?,?,?) ON CONFLICT (post_id) DO NOTHING",
                            item.get("postId"), item.get("label"),
                            toDouble(item.get("score")), item.get("confidence"),
                            item.get("method"), truncate(reasonOf(item)));
                }
            }
        }
        aggregateTopicSentiment();
    }

    /** 按话题聚合正负占比，供看板与预警规则读取 */
    private void aggregateTopicSentiment() {
        jdbcTemplate.update(
                "UPDATE topic t SET pos_ratio = s.pos_ratio, neg_ratio = s.neg_ratio " +
                "FROM (SELECT p.topic_id," +
                "             AVG(CASE WHEN r.label = 'POS' THEN 1.0 ELSE 0.0 END) AS pos_ratio," +
                "             AVG(CASE WHEN r.label = 'NEG' THEN 1.0 ELSE 0.0 END) AS neg_ratio" +
                "        FROM post p JOIN sentiment_result r ON r.post_id = p.post_id" +
                "       WHERE p.topic_id IS NOT NULL GROUP BY p.topic_id) s " +
                "WHERE t.topic_id = s.topic_id");
    }

    private static String reasonOf(Map<String, Object> item) {
        Object reason = item.get("reason");
        return reason == null ? "" : reason.toString();
    }

    /**
     * 按话题名幂等写入：已存在则累加帖子量、刷新时间窗口并替换关键词；
     * 不存在才插入。同一批次内名称相同的旧 ACTIVE 行一并归档，避免重复上榜。
     */
    @SuppressWarnings("unchecked")
    private void upsertTopic(Map<String, Object> topic) {
        Object rawName = topic.get("name");
        if (rawName == null) return;
        String name = rawName.toString();
        int postCount = toInt(topic.get("postCount"));
        Timestamp firstSeen = toTimestamp(topic.get("firstSeen"));
        Timestamp lastSeen = toTimestamp(topic.get("lastSeen"));

        List<Long> existing = jdbcTemplate.query(
                "SELECT topic_id FROM topic WHERE name=? AND status='ACTIVE' ORDER BY topic_id LIMIT 1",
                (rs, i) -> rs.getLong("topic_id"), name);

        Long topicId;
        if (existing.isEmpty()) {
            topicId = jdbcTemplate.queryForObject(
                    "INSERT INTO topic(name, heat, post_count, first_seen, last_seen, status) " +
                    "VALUES (?,?,?,?,?,'ACTIVE') RETURNING topic_id",
                    Long.class, name, 0.0, postCount, firstSeen, lastSeen);
        } else {
            topicId = existing.get(0);
            jdbcTemplate.update(
                    "UPDATE topic SET post_count = post_count + ?, " +
                    "first_seen = LEAST(COALESCE(first_seen, ?), ?), " +
                    "last_seen = GREATEST(COALESCE(last_seen, ?), ?) " +
                    "WHERE topic_id=?",
                    postCount, firstSeen, firstSeen, lastSeen, lastSeen, topicId);
            jdbcTemplate.update("DELETE FROM keyword WHERE topic_id=?", topicId);
        }
        if (topicId == null) return;

        List<Map<String, Object>> keywords = (List<Map<String, Object>>) topic.get("keywords");
        if (keywords != null) {
            for (Map<String, Object> kw : keywords) {
                jdbcTemplate.update(
                        "INSERT INTO keyword(topic_id, word, weight, \"rank\") VALUES (?,?,?,?)",
                        topicId, kw.get("word"), toDouble(kw.get("weight")), toInt(kw.get("rank")));
            }
        }

        List<String> postIds = (List<String>) topic.get("postIds");
        if (postIds != null) {
            for (String postId : postIds) {
                jdbcTemplate.update("UPDATE post SET topic_id=? WHERE post_id=?", topicId, postId);
            }
        }
    }

    /**
     * 对全部在榜话题重算热度（不只是本轮新话题），随后把超过 24 小时无更新的
     * 话题置为 ARCHIVED。前者保证热度随时间衰减，后者对应“落榜归档”。
     */
    private void refreshHeatAndArchive() {
        List<Map<String, Object>> active = jdbcTemplate.query(
                "SELECT topic_id, post_count, last_seen FROM topic WHERE status='ACTIVE' ORDER BY topic_id",
                (rs, i) -> {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("topicId", rs.getLong("topic_id"));
                    item.put("postCount", rs.getInt("post_count"));
                    Timestamp lastSeen = rs.getTimestamp("last_seen");
                    item.put("lastSeen", lastSeen == null ? null : lastSeen.toLocalDateTime().toString());
                    return item;
                });
        if (active.isEmpty()) return;

        LocalDateTime now = LocalDateTime.now();
        List<Map<String, Object>> heatItems = new ArrayList<>();
        for (Map<String, Object> row : active) {
            Long topicId = (Long) row.get("topicId");
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("topicId", topicId);
            item.put("postCount", row.get("postCount"));
            item.put("lastSeen", row.get("lastSeen"));
            item.put("platformCounts", platformCounts(topicId));
            item.put("recentCount", countInWindow(topicId,
                    now.minusHours(GROWTH_WINDOW_HOURS), now));
            item.put("previousCount", countInWindow(topicId,
                    now.minusHours(2L * GROWTH_WINDOW_HOURS), now.minusHours(GROWTH_WINDOW_HOURS)));
            heatItems.add(item);
        }

        Map<String, Object> heatResp = postJson("/heat", Map.of(
                "now", now.toString(),
                "windowHours", GROWTH_WINDOW_HOURS,
                "topics", heatItems));
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> scored = (List<Map<String, Object>>) heatResp.get("topics");
        if (scored != null) {
            for (Map<String, Object> item : scored) {
                // /heat 返回的 topicId 为字符串，topic_id 是 BIGINT，需转成数值再绑定
                jdbcTemplate.update("UPDATE topic SET heat=? WHERE topic_id=?",
                        toDouble(item.get("heat")), Long.valueOf(item.get("topicId").toString()));
            }
        }

        jdbcTemplate.update(
                "UPDATE topic SET status='ARCHIVED' " +
                "WHERE status='ACTIVE' AND last_seen IS NOT NULL AND last_seen < ?",
                Timestamp.valueOf(now.minusHours(ARCHIVE_AFTER_HOURS)));
    }

    /** 统计某话题在各平台的帖子数，供扩散度分量使用 */
    private Map<String, Integer> platformCounts(Long topicId) {
        Map<String, Integer> counts = new LinkedHashMap<>();
        jdbcTemplate.query(
                "SELECT platform, COUNT(*) AS c FROM post WHERE topic_id=? GROUP BY platform",
                rs -> {
                    counts.put(rs.getString("platform"), rs.getInt("c"));
                }, topicId);
        return counts;
    }

    /** 统计某话题在 [from, to) 内的帖子数，用于增速分量的当前窗与前窗 */
    private int countInWindow(Long topicId, LocalDateTime from, LocalDateTime to) {
        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM post WHERE topic_id=? AND publish_time >= ? AND publish_time < ?",
                Integer.class, topicId, Timestamp.valueOf(from), Timestamp.valueOf(to));
        return count == null ? 0 : count;
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> postJson(String path, Object body) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        Map<String, Object> resp = restTemplate.postForObject(
                algoBaseUrl + path, new HttpEntity<>(body, headers), Map.class);
        if (resp == null) throw new IllegalStateException("算法服务返回为空: " + path);
        return resp;
    }

    /**
     * 解析算法层返回的时间。
     * 正常情况是不带时区的本地墙钟串；若返回带偏移（如 +00:00），取墙钟部分，
     * 不做时区换算——算法层的时间语义就是本地墙钟，换算会把日期整体平移。
     */
    private Timestamp toTimestamp(Object isoTime) {
        if (isoTime == null) return null;
        String text = isoTime.toString();
        try {
            return Timestamp.valueOf(LocalDateTime.parse(text));
        } catch (DateTimeParseException e) {
            return Timestamp.valueOf(OffsetDateTime.parse(text).toLocalDateTime());
        }
    }

    private static int toInt(Object value) {
        return value instanceof Number number ? number.intValue() : Integer.parseInt(String.valueOf(value));
    }

    private static double toDouble(Object value) {
        return value instanceof Number number ? number.doubleValue() : Double.parseDouble(String.valueOf(value));
    }

    private String truncate(String s) {
        if (s == null) return "未知错误";
        return s.length() > 250 ? s.substring(0, 250) : s;
    }
}
