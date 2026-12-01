package com.sentitrend.control;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 控制类：SimHash 近似去重（对应类清单 Deduplicator）
 * simhashBits=64，hammingThreshold=3：与库中任一帖子汉明距离 ≤3 即判为重复。
 */
@Component
public class Deduplicator {

    private static final int BITS = 64;
    private static final int HAMMING_THRESHOLD = 3;

    private final JdbcTemplate jdbcTemplate;

    public Deduplicator(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    /** 计算 64 位 SimHash：按词频加权投票 */
    public long simhash(List<String> tokens) {
        Map<String, Integer> tf = new HashMap<>();
        for (String t : tokens) tf.merge(t, 1, Integer::sum);
        int[] v = new int[BITS];
        for (Map.Entry<String, Integer> e : tf.entrySet()) {
            long h = fnv1a64(e.getKey());
            int w = e.getValue();
            for (int i = 0; i < BITS; i++) {
                v[i] += ((h >>> i) & 1) == 1 ? w : -w;
            }
        }
        long fingerprint = 0L;
        for (int i = 0; i < BITS; i++) {
            if (v[i] > 0) fingerprint |= (1L << i);
        }
        return fingerprint;
    }

    /** 与库中已有帖子比对，汉明距离 ≤3 视为重复 */
    public boolean isDuplicate(long fingerprint) {
        List<Long> existing = jdbcTemplate.queryForList(
                "SELECT simhash FROM post WHERE simhash IS NOT NULL", Long.class);
        for (long e : existing) {
            if (Long.bitCount(fingerprint ^ e) <= HAMMING_THRESHOLD) return true;
        }
        return false;
    }

    /** 同 postId 已入库也视为重复（幂等约束：断点续跑不重复入库） */
    public boolean existsByPostId(String postId) {
        Integer n = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM post WHERE post_id = ?", Integer.class, postId);
        return n != null && n > 0;
    }

    private static long fnv1a64(String s) {
        long h = 0xcbf29ce484222325L;
        for (int i = 0; i < s.length(); i++) {
            h ^= s.charAt(i);
            h *= 0x100000001b3L;
        }
        return h;
    }
}
